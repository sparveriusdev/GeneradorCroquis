# ==============================================================================
# Archivo  : src/generador_croquis/services/lote.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.2.0 | 2026-12-17 | La capa de agrupación puede venir de un GeoPackage.
#   v1.1.0 | 2026-12-17 | plan_por_unidad(): una imagen por unidad predial,
#          |            | nombrada con su NPN. En los demás modos, las unidades
#          |            | prediales también salen si se pidieron. Motivo de los
#          |            | polígonos sueltos según el modo.
#   v1.0.0 | 2026-12-04 | Creación. Lote de croquis (pestaña «Masivo»): una
#          |            | imagen por construcción de otra capa del mismo
#          |            | archivo (cruce espacial) o por valor de un campo,
#          |            | nombrada con uno o dos campos; informalidades con la
#          |            | formal cercana de toda la capa; resumen en CSV.
# ==============================================================================
"""Generación de croquis en lote: una imagen por construcción o por valor de un campo."""

from __future__ import annotations

import csv
import dataclasses
import logging
import math
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import geopandas as gpd
import pandas as pd

from generador_croquis.config import ARCHIVO_RESUMEN_LOTE, FORMATOS_LOTE, Configuracion
from generador_croquis.data.fuentes import TITULO_CAPA, LecturaFuente
from generador_croquis.data.lector import LectorCapas
from generador_croquis.domain.exceptions import CroquisError
from generador_croquis.domain.models import (
    CapaCargada,
    Construccion,
    GrupoLote,
    OpcionesAcotado,
    ResultadoLote,
    SeleccionCampos,
)
from generador_croquis.services.agrupacion import agrupar_construcciones, agrupar_unidades
from generador_croquis.services.preparacion import preparar_capa

if TYPE_CHECKING:
    from generador_croquis.rendering.renderizador import Renderizador

log = logging.getLogger(__name__)

SIN_NOMBRE = "sin_nombre"
_NO_VALIDOS = re.compile(r'[<>:"/\\|?*\s]+')


def texto_nombre(valor: object) -> str:
    """Valor de un campo como parte de un nombre de archivo (1.0 → «1», sin caracteres raros)."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)) or valor is pd.NA:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return _NO_VALIDOS.sub("_", str(valor).strip()).strip("._")


def nombre_archivo(valores: Sequence[object]) -> str:
    """Une los valores con guion bajo, p. ej. ``CODIGO_CONSTRUCCION`` + ``ETIQUETA``."""
    return "_".join(t for t in map(texto_nombre, valores) if t) or SIN_NOMBRE


def _sin_repetidos(grupos: list[GrupoLote]) -> list[GrupoLote]:
    """Ordena por nombre y numera los repetidos (``_2``, ``_3``…) para no sobrescribirlos."""
    vistos: dict[str, int] = {}
    resultado = []
    for g in sorted(grupos, key=lambda g: g.nombre):
        vistos[g.nombre] = vistos.get(g.nombre, 0) + 1
        n = vistos[g.nombre]
        resultado.append(g if n == 1 else dataclasses.replace(g, nombre=f"{g.nombre}_{n}"))
    return resultado


def asignar_a_grupos(unidades: gpd.GeoDataFrame, grupos: gpd.GeoDataFrame) -> pd.Series:
    """Grupo (índice en ``grupos``) de cada unidad: el que contiene su punto interior o, si
    ninguno, el que más se superpone con ella. NaN si no toca ninguno."""
    puntos = gpd.GeoDataFrame(geometry=unidades.geometry.representative_point(), crs=unidades.crs)
    cruce = gpd.sjoin(puntos, grupos[[grupos.geometry.name]], predicate="within", how="left")
    asignacion = cruce["index_right"].groupby(level=0).first().reindex(unidades.index)
    asignacion = asignacion.astype(object)
    for i in asignacion[asignacion.isna()].index:
        superpuesta = grupos.geometry.intersection(unidades.geometry[i]).area
        if superpuesta.max() > 0:
            asignacion[i] = superpuesta.idxmax()
    return asignacion


def plan_por_capa(
    capa: CapaCargada, grupos: gpd.GeoDataFrame, campos_nombre: Sequence[str]
) -> tuple[list[GrupoLote], list]:
    """Una imagen por polígono de ``grupos``. Devuelve el plan y las unidades sueltas."""
    asignacion = asignar_a_grupos(capa.gdf, grupos)
    plan = []
    for j, fila in grupos.iterrows():
        indices = tuple(asignacion.index[asignacion == j])
        nombre = nombre_archivo([fila[c] for c in campos_nombre if c in grupos.columns])
        plan.append(GrupoLote(nombre, indices))
    return _sin_repetidos(plan), list(asignacion.index[asignacion.isna()])


def plan_por_campo(capa: CapaCargada, campo: str) -> tuple[list[GrupoLote], list]:
    """Una imagen por valor de ``campo``; los polígonos sin valor quedan sueltos."""
    valores = capa.gdf[campo]
    con_valor = valores.notna()
    plan = [
        GrupoLote(nombre_archivo([valor]), tuple(grupo.index))
        for valor, grupo in capa.gdf[con_valor].groupby(valores[con_valor], sort=True)
    ]
    return _sin_repetidos(plan), list(capa.gdf.index[~con_valor])


def plan_por_unidad(capa: CapaCargada, campo: str) -> tuple[list[GrupoLote], list]:
    """Una imagen por unidad predial, con su código como nombre. Quedan sueltos los polígonos
    que no son de propiedad horizontal; las zonas comunes no (salen en gris)."""
    unidades = capa.unidades(campo)
    indices: dict[str, list] = {}
    for i, unidad in unidades.dropna().items():
        if not unidad.es_comun:
            indices.setdefault(unidad.codigo, []).append(i)
    plan = [GrupoLote(nombre_archivo([c]), tuple(ix)) for c, ix in indices.items()]
    return _sin_repetidos(plan), list(unidades.index[unidades.isna()])


class ServicioLote:
    """Lee la capa de agrupación y genera una imagen por grupo."""

    def __init__(
        self, lector: LectorCapas, renderizador: Renderizador, config: Configuracion | None = None
    ):
        self._lector = lector
        self._renderizador = renderizador
        self._config = config or Configuracion()

    # ── capa de agrupación ──────────────────────────────────────────────────

    @staticmethod
    def capas_agrupacion(capa: CapaCargada) -> list[str]:
        """Otras capas del mismo archivo (GDB o GeoPackage, también dentro de un .zip)."""
        if capa.origen is None:
            return []
        for paso in capa.origen.pasos:
            if paso.titulo == TITULO_CAPA:
                return [c for c in paso.opciones if c != paso.respuesta]
        return []

    def leer_agrupacion(self, capa: CapaCargada, nombre_capa: str) -> gpd.GeoDataFrame:
        """Abre ``nombre_capa`` del mismo archivo, con las mismas elecciones que la capa."""
        if capa.origen is None:
            raise CroquisError("No se sabe de qué archivo salió la capa. Vuelva a abrirla.")
        respuestas = {p.titulo: p.respuesta for p in capa.origen.pasos}
        respuestas[TITULO_CAPA] = nombre_capa

        def selector(titulo: str, _mensaje: str, opciones: Sequence[str]) -> str | None:
            respuesta = respuestas.get(titulo)
            return respuesta if respuesta in opciones else None

        lectura = self._lector.leer(capa.origen.ruta, selector)
        grupos = preparar_capa(
            LecturaFuente(lectura.gdf, lectura.nombre), self._config.epsg_metros
        ).gdf
        if capa.gdf.crs is not None and grupos.crs is not None and grupos.crs != capa.gdf.crs:
            grupos = grupos.to_crs(capa.gdf.crs)
        return grupos

    # ── generación ──────────────────────────────────────────────────────────

    @staticmethod
    def existentes(carpeta: str | Path, formato: str) -> int:
        """Imágenes del formato que ya hay en la carpeta (se sobrescriben las del mismo nombre)."""
        carpeta = Path(carpeta)
        if not carpeta.is_dir():
            return 0
        return sum(1 for p in carpeta.iterdir() if p.suffix.lower() == FORMATOS_LOTE[formato])

    def construcciones(
        self, capa: CapaCargada, grupo: GrupoLote, seleccion: SeleccionCampos
    ) -> list[Construccion]:
        """Croquis de un grupo: sus unidades prediales (si se piden), sus formales y, si se
        piden, sus informalidades con la formal cercana de toda la capa como referencia."""
        resultado = agrupar_unidades(capa, seleccion, grupo.indices)
        if seleccion.unidad_activa:  # ni las unidades ni sus zonas comunes se dibujan de nuevo
            unidades = capa.unidades(seleccion.unidad_activa)
            grupo = dataclasses.replace(
                grupo, indices=tuple(i for i in grupo.indices if unidades[i] is None)
            )
            seleccion = dataclasses.replace(seleccion, por_unidad=False)
            if not grupo.indices:
                return resultado
        propias = capa.gdf.loc[list(grupo.indices)]
        informal = capa.predios_informales[propias.index].notna()
        if not informal.all():
            formales = dataclasses.replace(capa, gdf=propias[~informal])
            resultado += agrupar_construcciones(formales, seleccion)
        if seleccion.incluir_informales and informal.any():
            todas_formales = capa.gdf[capa.predios_informales.isna()]
            sub = dataclasses.replace(capa, gdf=pd.concat([propias[informal], todas_formales]))
            resultado += [c for c in agrupar_construcciones(sub, seleccion) if c.es_informal]
        return resultado

    def generar(
        self,
        capa: CapaCargada,
        plan: Sequence[GrupoLote],
        sueltas: Sequence,
        seleccion: SeleccionCampos,
        opciones: OpcionesAcotado,
        carpeta: str | Path,
        formato: str,
        reportar: Callable[[float], None] = lambda _f: None,
        cancelado: Callable[[], bool] = lambda: False,
        motivo_sueltas: str = "fuera de toda construcción",
    ) -> ResultadoLote:
        carpeta = Path(carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        extension = FORMATOS_LOTE[formato]
        filas: list[tuple[str, str, int, int, str]] = []
        imagenes = informales = omitidos = 0
        errores: list[str] = []
        cancelo = False
        for n, grupo in enumerate(plan):
            if cancelado():
                cancelo = True
                break
            reportar(n / len(plan))
            archivo = f"{grupo.nombre}{extension}"
            try:
                construcciones = (
                    self.construcciones(capa, grupo, seleccion) if grupo.indices else []
                )
                if not construcciones:
                    omitidos += 1
                    nota = (
                        "sin polígonos"
                        if not grupo.indices
                        else "solo zonas comunes o informalidades sin croquis pedido"
                        if seleccion.unidad_activa
                        else "solo informalidades (no se pidió su croquis)"
                    )
                    filas.append(("", "omitido", 0, len(grupo.indices), f"{grupo.nombre}: {nota}"))
                    continue
                figura = self._renderizador.renderizar(construcciones, opciones)
                try:
                    self._renderizador.exportar(figura, carpeta / archivo)
                finally:
                    figura.clear()
                imagenes += 1
                n_inf = sum(c.es_informal for c in construcciones)
                informales += n_inf > 0
                tipo = (
                    "informal" if n_inf == len(construcciones) else "mixta" if n_inf else "formal"
                )
                if all(c.es_unidad for c in construcciones):
                    tipo = "unidad predial"
                filas.append((archivo, tipo, len(construcciones), len(grupo.indices), ""))
            except Exception as exc:  # un grupo con problemas no detiene el lote
                if not isinstance(exc, CroquisError):
                    log.exception("Lote: error en %s", grupo.nombre)
                errores.append(f"{grupo.nombre}: {exc}")
                filas.append(("", "error", 0, len(grupo.indices), f"{grupo.nombre}: {exc}"))
        if not cancelo:
            reportar(1.0)

        for i in sueltas:
            filas.append(("", "suelta", 0, 1, f"polígono {i} {motivo_sueltas}"))
        resumen = carpeta / ARCHIVO_RESUMEN_LOTE
        with resumen.open("w", newline="", encoding="utf-8-sig") as f:  # Excel lo abre bien
            escritor = csv.writer(f, delimiter=";")
            escritor.writerow(["archivo", "tipo", "croquis", "poligonos", "nota"])
            escritor.writerows(filas)
        return ResultadoLote(
            carpeta=carpeta,
            imagenes=imagenes,
            con_informalidades=informales,
            omitidos=omitidos,
            unidades_sueltas=len(sueltas),
            motivo_sueltas=motivo_sueltas,
            errores=tuple(errores),
            cancelado=cancelo,
            resumen=resumen,
        )
