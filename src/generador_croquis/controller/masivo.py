# ==============================================================================
# Archivo  : src/generador_croquis/controller/masivo.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.1.0 | 2026-12-17 | Modo «Unidad predial»: una imagen por unidad, con el
#          |            | campo elegido en «Generador». Motivo de los polígonos
#          |            | sueltos según el modo.
#   v1.0.0 | 2026-12-04 | Creación. Controlador de la pestaña «Masivo»: usa
#          |            | la capa y los campos de «Generador», propone la capa
#          |            | de agrupación y los campos del nombre, y genera el
#          |            | lote en segundo plano con progreso y cancelación.
# ==============================================================================
"""Controlador de la pestaña «Masivo» (una imagen por construcción)."""

from __future__ import annotations

import dataclasses
import logging
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import geopandas as gpd

from generador_croquis.config import FORMATOS_LOTE, OPCION_NINGUNO
from generador_croquis.controller.acerca_de import EjecutorTareas
from generador_croquis.domain.exceptions import CroquisError
from generador_croquis.domain.models import (
    CapaCargada,
    OpcionesAcotado,
    ResultadoLote,
    SeleccionCampos,
)
from generador_croquis.domain.npn import es_npn
from generador_croquis.services.lote import (
    ServicioLote,
    nombre_archivo,
    plan_por_campo,
    plan_por_capa,
    plan_por_unidad,
)

log = logging.getLogger(__name__)

POR_CAPA = "capa"
POR_CAMPO = "campo"
POR_UNIDAD = "unidad"
SIN_CAPA = "Abra primero un archivo en la pestaña «Generador»."

Configuracion = Callable[[], tuple[CapaCargada, SeleccionCampos, OpcionesAcotado]]


class VistaMasivo(Protocol):
    def mostrar_capa(self, texto: str, lista: bool) -> None:
        """Describe la capa de unidades; ``lista`` habilita la pestaña."""
        ...

    def configurar_agrupacion(
        self, capas: Sequence[str], capa: str | None, campos: Sequence[str], campo: str | None
    ) -> None:
        """Sin ``capas`` solo se ofrece agrupar por campo."""
        ...

    def configurar_unidades(self, cantidad: int, sugerir: bool) -> None:
        """Unidades prediales detectadas; con ``sugerir`` se elige ese modo."""
        ...

    def configurar_nombre(
        self, campos: Sequence[str], campo1: str | None, campo2: str | None
    ) -> None: ...

    def mostrar_ejemplo(self, nombre: str) -> None:
        """Nombre de archivo de ejemplo, sin extensión ("" si aún no hay)."""
        ...

    def mostrar_estado(self, texto: str) -> None: ...

    def mostrar_progreso(self, fraccion: float | None) -> None: ...

    def trabajando(self, activo: bool) -> None: ...

    def confirmar(self, titulo: str, mensaje: str) -> bool: ...

    def mostrar_aviso(self, titulo: str, mensaje: str) -> None: ...

    def mostrar_error(self, titulo: str, mensaje: str) -> None: ...

    def mostrar_exito(self, titulo: str, mensaje: str) -> None: ...


def _campo(valor: str | None) -> str | None:
    return None if not valor or valor == OPCION_NINGUNO else valor


def _buscar(campos: Sequence[str], *nombres: str) -> str | None:
    por_nombre = {c.lower(): c for c in campos}
    return next((por_nombre[n] for n in nombres if n in por_nombre), None)


def _sugerir_capa(capas: Sequence[str]) -> str | None:
    """La capa de construcciones (no la de unidades ni la de terrenos), si existe."""
    for capa in capas:
        nombre = capa.lower()
        if "construccion" in nombre and "unidad" not in nombre:
            return capa
    return capas[0] if capas else None


def _sugerir_nombre(grupos: gpd.GeoDataFrame) -> tuple[str | None, str | None]:
    """Código de la construcción (o el primer campo con NPN) + ETIQUETA, si existen."""
    campos = [c for c in grupos.columns if c != grupos.geometry.name]
    codigo = _buscar(campos, "codigo_construccion", "codigo", "codigo_terreno", "terreno_codigo")
    if codigo is None:
        codigo = next((c for c in campos if grupos[c].map(es_npn).any()), None)
    return codigo, _buscar(campos, "etiqueta")


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


@dataclass
class EstadoMasivo:
    capa: CapaCargada | None = None
    grupos: gpd.GeoDataFrame | None = None  # capa de agrupación leída
    nombre_grupos: str | None = None


class ControladorMasivo:
    def __init__(
        self,
        vista: VistaMasivo,
        servicio: ServicioLote,
        ejecutor: EjecutorTareas,
        configuracion: Configuracion,
    ):
        self._vista = vista
        self._servicio = servicio
        self._ejecutor = ejecutor
        self._configuracion = configuracion
        self._cancelar = threading.Event()
        self.estado = EstadoMasivo()
        self.ultimo: ResultadoLote | None = None
        self._modo_unidad = False  # modo propuesto al abrir la capa

    # ── eventos ──────────────────────────────────────────────────────────────

    def capa_cargada(self, capa: CapaCargada | None) -> None:
        """La pestaña «Generador» abrió (o no pudo abrir) un archivo."""
        self.estado = EstadoMasivo(capa=capa)
        if capa is None:
            self._vista.mostrar_capa(SIN_CAPA, False)
            self._vista.configurar_agrupacion([], None, [], None)
            self._vista.configurar_unidades(0, False)
            self._vista.configurar_nombre([], None, None)
            self._vista.mostrar_ejemplo("")
            return
        self._vista.mostrar_capa(
            f"Capa de unidades: {capa.nombre} "
            f"({_plural(capa.num_poligonos, 'polígono', 'polígonos')}).",
            True,
        )
        capas = self._servicio.capas_agrupacion(capa)
        capa_sugerida = _sugerir_capa(capas)
        self._vista.configurar_agrupacion(capas, capa_sugerida, capa.campos, capa.campo_npn)
        unidades, _comunes = capa.contar_unidades(capa.campo_npn)
        # Solo se propone si toda la capa es de propiedad horizontal: lo demás no saldría.
        todo_ph = bool(unidades) and bool(capa.unidades(capa.campo_npn).notna().all())
        self._vista.configurar_unidades(unidades, todo_ph)
        self._modo_unidad = todo_ph
        if capa_sugerida:
            self.cambiar_capa_agrupacion(capa_sugerida)
        else:
            self._vista.configurar_nombre([], None, None)
            modo = POR_UNIDAD if self._modo_unidad else POR_CAMPO
            self.cambiar_nombre(modo, capa.campo_npn, None, None)

    def cambiar_capa_agrupacion(self, nombre: str | None) -> None:
        """Lee la capa de agrupación (en segundo plano) y propone los campos del nombre."""
        capa = self.estado.capa
        nombre = _campo(nombre)
        if capa is None or nombre is None:
            return
        self._vista.trabajando(True)
        self._vista.mostrar_estado(f"Leyendo la capa «{nombre}»…")
        self._ejecutor.ejecutar(
            lambda _reportar: self._servicio.leer_agrupacion(capa, nombre),
            lambda grupos: self._al_leer_agrupacion(capa, nombre, grupos),
            self._fallo("No se pudo leer la capa de agrupación"),
        )

    def cambiar_nombre(
        self, modo: str, agrupacion: str | None, campo1: str | None, campo2: str | None
    ) -> None:
        """Muestra un ejemplo del nombre de archivo."""
        ejemplo = ""
        capa, grupos = self.estado.capa, self.estado.grupos
        if modo == POR_CAPA and grupos is not None and not grupos.empty:
            campos = [c for c in (_campo(campo1), _campo(campo2)) if c]
            ejemplo = nombre_archivo([grupos.iloc[0][c] for c in campos])
        elif modo == POR_CAMPO and capa is not None and _campo(agrupacion):
            valores = capa.gdf[_campo(agrupacion)].dropna()
            ejemplo = nombre_archivo([valores.iloc[0]]) if not valores.empty else ""
        elif modo == POR_UNIDAD and capa is not None:
            plan, _ = plan_por_unidad(capa, self._campo_unidad(capa))
            ejemplo = plan[0].nombre if plan else ""
        self._vista.mostrar_ejemplo(ejemplo)

    def _campo_unidad(self, capa: CapaCargada) -> str | None:
        """Campo de la unidad elegido en «Generador»; si aún no hay, el NPN detectado."""
        try:
            return self._configuracion()[1].campo_unidad or capa.campo_npn
        except CroquisError:  # p. ej. una tolerancia a medio escribir
            return capa.campo_npn

    def generar(
        self,
        modo: str,
        agrupacion: str | None,
        campo1: str | None,
        campo2: str | None,
        carpeta: str | None,
        formato: str,
    ) -> None:
        try:
            capa, seleccion, opciones = self._configuracion()
        except CroquisError as exc:
            self._vista.mostrar_aviso("Falta información", str(exc))
            return
        if not carpeta:
            self._vista.mostrar_aviso("Falta la carpeta", "Elija la carpeta de salida.")
            return
        if formato not in FORMATOS_LOTE:
            self._vista.mostrar_aviso("Formato", f"Elija un formato: {', '.join(FORMATOS_LOTE)}.")
            return

        motivo = "fuera de toda construcción"
        if modo == POR_UNIDAD:
            plan, sueltas = plan_por_unidad(capa, seleccion.campo_unidad)
            if not plan:
                self._vista.mostrar_aviso(
                    "No hay unidades prediales",
                    "Elija el campo de la unidad predial en la pestaña «Generador», sección "
                    "«Propiedad horizontal».",
                )
                return
            seleccion = dataclasses.replace(seleccion, por_unidad=True)
            motivo = "sin unidad predial"
        elif modo == POR_CAPA:
            grupos = self.estado.grupos
            if grupos is None or self.estado.nombre_grupos != _campo(agrupacion):
                self._vista.mostrar_aviso(
                    "Falta la capa",
                    "Elija la capa con las construcciones (una imagen por cada una).",
                )
                return
            campos = [c for c in (_campo(campo1), _campo(campo2)) if c]
            if not campos:
                self._vista.mostrar_aviso(
                    "Falta el nombre", "Elija al menos un campo para nombrar los archivos."
                )
                return
            plan, sueltas = plan_por_capa(capa, grupos, campos)
        else:
            campo = _campo(agrupacion)
            if campo is None:
                self._vista.mostrar_aviso(
                    "Falta el campo", "Elija el campo que agrupa (una imagen por cada valor)."
                )
                return
            plan, sueltas = plan_por_campo(capa, campo)
            motivo = f"sin valor en «{campo}»"

        existentes = self._servicio.existentes(carpeta, formato)
        mensaje = f"Se generarán hasta {_plural(len(plan), 'imagen', 'imágenes')} {formato}"
        mensaje += f" en:\n{carpeta}\n\n"
        if existentes:
            mensaje += (
                f"La carpeta ya tiene {_plural(existentes, 'imagen', 'imágenes')} {formato}: "
                "las que tengan el mismo nombre se sobrescribirán.\n\n"
            )
        if not self._vista.confirmar("Generar lote", mensaje + "¿Desea continuar?"):
            return

        self._cancelar.clear()
        self._vista.trabajando(True)
        self._vista.mostrar_progreso(0.0)
        self._vista.mostrar_estado(f"Generando {len(plan)} imágenes…")
        self._ejecutor.ejecutar(
            lambda reportar: self._servicio.generar(
                capa,
                plan,
                sueltas,
                seleccion,
                opciones,
                Path(carpeta),
                formato,
                reportar,
                self._cancelar.is_set,
                motivo,
            ),
            self._al_terminar,
            self._fallo("No se pudo generar el lote"),
            lambda fraccion: self._al_progresar(fraccion, len(plan)),
        )

    def cancelar(self) -> None:
        self._cancelar.set()
        self._vista.mostrar_estado("Cancelando al terminar la imagen actual…")

    # ── callbacks ────────────────────────────────────────────────────────────

    def _al_leer_agrupacion(self, capa: CapaCargada, nombre: str, grupos: gpd.GeoDataFrame) -> None:
        self._vista.trabajando(False)
        if self.estado.capa is not capa:  # se abrió otro archivo mientras tanto
            return
        self.estado.grupos, self.estado.nombre_grupos = grupos, nombre
        campo1, campo2 = _sugerir_nombre(grupos)
        campos = [c for c in grupos.columns if c != grupos.geometry.name]
        self._vista.configurar_nombre(campos, campo1, campo2)
        self.cambiar_nombre(POR_UNIDAD if self._modo_unidad else POR_CAPA, nombre, campo1, campo2)
        self._modo_unidad = False
        self._vista.mostrar_estado(
            f"«{nombre}»: {_plural(len(grupos), 'construcción', 'construcciones')} "
            "(una imagen por cada una)."
        )

    def _al_progresar(self, fraccion: float, total: int) -> None:
        self._vista.mostrar_progreso(fraccion)
        hechas = min(total, round(fraccion * total))
        self._vista.mostrar_estado(f"Generando imágenes… {hechas} de {total}")

    def _al_terminar(self, resultado: ResultadoLote) -> None:
        self.ultimo = resultado
        self._vista.trabajando(False)
        self._vista.mostrar_progreso(None)
        lineas = [
            f"{_plural(resultado.imagenes, 'imagen generada', 'imágenes generadas')}"
            + (
                f" ({resultado.con_informalidades} con informalidades)."
                if resultado.con_informalidades
                else "."
            )
        ]
        if resultado.omitidos:
            lineas.append(f"{_plural(resultado.omitidos, 'grupo', 'grupos')} sin nada que dibujar.")
        if resultado.unidades_sueltas:
            n = resultado.unidades_sueltas
            lineas.append(
                f"{_plural(n, 'polígono', 'polígonos')} {resultado.motivo_sueltas}: "
                f"{'no se dibujó' if n == 1 else 'no se dibujaron'} (vea el resumen)."
            )
        if resultado.errores:
            lineas.append(f"{_plural(len(resultado.errores), 'error', 'errores')}:")
            lineas += [f"  • {e}" for e in resultado.errores[:5]]
        lineas.append(f"\nCarpeta: {resultado.carpeta}")
        if resultado.resumen:
            lineas.append(f"Resumen: {resultado.resumen.name}")
        texto = "\n".join(lineas)
        titulo = "Lote cancelado" if resultado.cancelado else "Lote terminado"
        self._vista.mostrar_estado(f"{titulo}: {lineas[0]}")
        if resultado.errores or resultado.cancelado:
            self._vista.mostrar_aviso(titulo, texto)
        else:
            self._vista.mostrar_exito(titulo, texto)

    def _fallo(self, contexto: str) -> Callable[[Exception], None]:
        def manejar(exc: Exception) -> None:
            self._vista.trabajando(False)
            self._vista.mostrar_progreso(None)
            if isinstance(exc, CroquisError):
                log.warning("%s: %s", contexto, exc)
            else:
                log.error("%s", contexto, exc_info=exc)
            self._vista.mostrar_estado(f"{contexto}.")
            self._vista.mostrar_error(contexto, str(exc))

        return manejar
