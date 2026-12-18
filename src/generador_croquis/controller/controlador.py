# ==============================================================================
# Archivo  : src/generador_croquis/controller/controlador.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.9.0 | 2026-12-17 | Mensaje inicial con GeoPackage.
#   v1.8.0 | 2026-12-17 | Propiedad horizontal: detecta las unidades prediales
#          |            | por el NPN o con el campo que elija el usuario
#          |            | (cambiar_campo_unidad) y dibuja un croquis por unidad.
#   v1.7.0 | 2026-12-04 | Capas sin dominio en el campo de uso: al abrir o al
#          |            | cambiar el campo, ofrece aplicar el dominio de usos
#          |            | incluido o uno desde un CSV.
#   v1.6.0 | 2026-12-04 | configuracion(): capa, campos y acotado validados
#          |            | (los usa también el lote). suscribir(): avisa a la
#          |            | pestaña «Masivo» cuando cambia la capa abierta.
#   v1.5.0 | 2026-11-20 | Informalidades: al cargar se informan a la vista
#          |            | (mostrar_informalidades) y generar() recibe si se
#          |            | dibuja su croquis adicional. El estado cuenta los
#          |            | croquis realmente dibujados.
#   v1.4.0 | 2026-11-06 | Campo de uso: se sugiere al cargar y se pasa en
#          |            | SeleccionCampos al generar (convenciones con uso).
#   v1.3.0 | 2026-11-05 | Significado del campo de pisos: se detecta al cargar
#          |            | y al cambiar el campo (cambiar_campo_pisos) y llega
#          |            | a generar().
#   v1.2.0 | 2026-11-05 | cambiar_agrupacion(): el resumen sigue al campo
#          |            | elegido. generar() recibe las opciones de acotado (solo
#          |            | vértices principales y tolerancia, con coma o punto
#          |            | decimal) y avisa si alguna cota quedó sin espacio.
#   v1.1.0 | 2026-11-05 | Separa el resumen de la capa (mostrar_resumen) de
#          |            | los mensajes de estado (mostrar_estado). Textos más
#          |            | claros que indican el siguiente paso al usuario.
#   v1.0.0 | 2026-11-05 | Creación. Extrae de AplicacionCroquis la lógica de
#          |            | flujo (cargar, generar, guardar) y el estado de la
#          |            | sesión. Manejo de errores unificado (DRY): errores
#          |            | esperados -> mensaje; inesperados -> log + mensaje.
# ==============================================================================
"""Controlador principal de la aplicación (MVC)."""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from generador_croquis.config import (
    ARCHIVO_LOG,
    NOMBRE_DOMINIO_USO,
    OPCION_NINGUNO,
    TOLERANCIA_PRINCIPALES,
)
from generador_croquis.controller.vista import VistaCroquis
from generador_croquis.domain.exceptions import (
    CroquisError,
    OpcionInvalidaError,
    OperacionCanceladaError,
)
from generador_croquis.domain.models import (
    CapaCargada,
    OpcionesAcotado,
    ResumenCapa,
    SeleccionCampos,
    SignificadoPisos,
)
from generador_croquis.services.deteccion_campos import detectar_significado_pisos
from generador_croquis.services.dominios import (
    aplicar_dominio,
    codigos_sin_dominio,
    reconocidos,
    texto_reconocidos,
)
from generador_croquis.services.servicio_croquis import ServicioCroquis

if TYPE_CHECKING:
    from matplotlib.figure import Figure

log = logging.getLogger(__name__)

MENSAJE_INICIAL = "Abra un Shapefile, un GeoPackage, un .zip o una carpeta GDB para comenzar."
OPCION_DOMINIO_CSV = "Cargar el dominio desde un archivo CSV…"
OPCION_SIN_DOMINIO = "No aplicar (los croquis muestran los códigos)"


@dataclass
class EstadoSesion:
    """Estado mutable de la sesión de trabajo (modelo de la vista)."""

    capa: CapaCargada | None = None
    resumen: ResumenCapa | None = None
    figura: Figure | None = None
    # Campos por los que ya se preguntó si aplicar un dominio (una vez por capa y campo).
    dominio_preguntado: set[str] = field(default_factory=set)


def _normalizar_campo(valor: str | None) -> str | None:
    return None if not valor or valor == OPCION_NINGUNO else valor


def _opciones_acotado(solo_principales: bool, tolerancia: str | float) -> OpcionesAcotado:
    """Interpreta la tolerancia escrita por el usuario (acepta coma o punto decimal)."""
    try:
        valor = float(str(tolerancia).strip().replace(",", "."))
    except ValueError:
        raise OpcionInvalidaError("Escriba la tolerancia en metros, por ejemplo 0,15.") from None
    return OpcionesAcotado(solo_principales=bool(solo_principales), tolerancia=valor)


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _detalle_informalidades(capa: CapaCargada) -> str:
    if not capa.num_informales:
        return "Esta capa no tiene."
    predios = ", ".join(capa.nombres_predios_informales)
    return (
        f"{_plural(capa.num_informales, 'polígono informal', 'polígonos informales')} "
        f"(predio {predios}, según «{capa.campo_npn}»)."
    )


def _detalle_unidades(capa: CapaCargada, campo: str | None) -> str:
    unidades, comunes = capa.contar_unidades(campo)
    if not unidades:
        return f"«{campo}» no tiene unidades prediales." if campo else ""
    detalle = f"{_plural(unidades, 'unidad predial', 'unidades prediales')} según «{campo}»"
    if comunes:
        detalle += f" y {_plural(comunes, 'polígono', 'polígonos')} de zonas comunes (solo en gris)"
    return f"{detalle}."


class ControladorCroquis:
    """Recibe eventos de la vista, invoca casos de uso y actualiza la vista."""

    def __init__(self, vista: VistaCroquis, servicio: ServicioCroquis):
        self._vista = vista
        self._servicio = servicio
        self.estado = EstadoSesion()
        self._oyentes: list[Callable[[CapaCargada | None], None]] = []

    # ── eventos de la vista ──────────────────────────────────────────────────

    def iniciar(self) -> None:
        self._vista.mostrar_estado(MENSAJE_INICIAL)

    def cargar_archivo(self, ruta: str | Path) -> None:
        self._vista.mostrar_estado(f"Leyendo «{Path(ruta).name}»…")
        if self._ejecutar("No se pudo abrir el archivo", lambda: self._cargar(ruta)):
            return
        # Error o cancelación: no se deja una capa a medias.
        self.estado.capa = None
        self.estado.resumen = None
        self._descartar_figura()
        self._vista.mostrar_resumen([], [])
        self._vista.mostrar_informalidades(0, "")
        self._vista.configurar_unidad([], None)
        self._vista.mostrar_unidades(0, "")
        self._vista.habilitar_generar(False)
        self._avisar(None)

    def cambiar_agrupacion(self, campo_id: str | None) -> None:
        """Actualiza el resumen cuando el usuario cambia el campo identificador."""
        if self.estado.resumen is not None:
            filas = self.estado.resumen.filas(_normalizar_campo(campo_id), usar_sugerido=False)
            self._vista.mostrar_resumen(filas, list(self.estado.resumen.capa.avisos))

    def cambiar_campo_pisos(self, campo_pisos: str | None) -> None:
        """Propone el significado del campo de pisos según su nombre."""
        campo = _normalizar_campo(campo_pisos)
        self._vista.mostrar_significado_pisos(detectar_significado_pisos(campo), campo is not None)

    def cambiar_campo_uso(self, campo_uso: str | None) -> None:
        """Si el nuevo campo de uso tiene códigos sin dominio, ofrece aplicar uno."""
        if self.estado.capa is not None:
            self._ofrecer_dominio(_normalizar_campo(campo_uso))

    def cambiar_campo_unidad(self, campo_unidad: str | None) -> None:
        """Cuenta las unidades prediales del campo elegido y ofrece su croquis."""
        capa = self.estado.capa
        if capa is not None:
            campo = _normalizar_campo(campo_unidad)
            self._vista.mostrar_unidades(
                capa.contar_unidades(campo)[0], _detalle_unidades(capa, campo)
            )

    def suscribir(self, oyente: Callable[[CapaCargada | None], None]) -> None:
        """``oyente`` recibe la capa cada vez que se abre un archivo (None si falla)."""
        self._oyentes.append(oyente)

    def configuracion(
        self,
        campo_id: str | None,
        campo_pisos: str | None,
        solo_principales: bool = True,
        tolerancia: str | float = TOLERANCIA_PRINCIPALES,
        significado_pisos: str | SignificadoPisos = SignificadoPisos.TOTAL,
        campo_uso: str | None = None,
        incluir_informales: bool = False,
        campo_unidad: str | None = None,
        por_unidad: bool = False,
    ) -> tuple[CapaCargada, SeleccionCampos, OpcionesAcotado]:
        """Capa abierta y opciones elegidas. Lanza CroquisError si falta algo."""
        capa = self.estado.capa
        if capa is None:
            raise CroquisError("Primero abra un archivo de datos en la pestaña «Generador».")
        opciones = _opciones_acotado(solo_principales, tolerancia)
        campo_unidad = _normalizar_campo(campo_unidad)
        seleccion = SeleccionCampos(
            _normalizar_campo(campo_id),
            _normalizar_campo(campo_pisos),
            SignificadoPisos(significado_pisos),
            _normalizar_campo(campo_uso),
            bool(incluir_informales) and capa.num_informales > 0,
            campo_unidad,
            bool(por_unidad) and capa.contar_unidades(campo_unidad)[0] > 0,
        )
        return capa, seleccion, opciones

    def generar(
        self,
        campo_id: str | None,
        campo_pisos: str | None,
        solo_principales: bool = True,
        tolerancia: str | float = TOLERANCIA_PRINCIPALES,
        significado_pisos: str | SignificadoPisos = SignificadoPisos.TOTAL,
        campo_uso: str | None = None,
        incluir_informales: bool = False,
        campo_unidad: str | None = None,
        por_unidad: bool = False,
    ) -> None:
        if self.estado.capa is None:
            self._vista.mostrar_aviso("Falta el archivo", "Primero abra un archivo de datos.")
            return
        try:
            capa, seleccion, opciones = self.configuracion(
                campo_id,
                campo_pisos,
                solo_principales,
                tolerancia,
                significado_pisos,
                campo_uso,
                incluir_informales,
                campo_unidad,
                por_unidad,
            )
        except OpcionInvalidaError as exc:
            self._vista.mostrar_aviso("Tolerancia no válida", str(exc))
            return

        n = self._servicio.requiere_confirmacion(capa, seleccion)
        if n is not None and not self._vista.confirmar(
            "Muchas construcciones",
            f"Se dibujarán {n} croquis en una sola lámina.\n"
            "Puede tardar y consumir bastante memoria.\n\n¿Desea continuar?",
        ):
            return

        def accion() -> None:
            self._descartar_figura()
            self._vista.mostrar_estado("Dibujando croquis…")
            self.estado.figura = self._servicio.generar_figura(capa, seleccion, opciones)
            self._vista.mostrar_figura(self.estado.figura)
            self._vista.habilitar_guardar(True)
            total = self._servicio.croquis_generados
            mensaje = f"Listo: {_plural(total, 'croquis generado', 'croquis generados')}"
            partes = []
            if seleccion.por_unidad:
                unidades = capa.contar_unidades(seleccion.campo_unidad)[0]
                partes.append(f"{unidades} de unidades prediales")
            if seleccion.incluir_informales:
                adicionales = total - capa.contar_construcciones(
                    seleccion.campo_id, False, seleccion.unidad_activa
                )
                partes.append(f"{adicionales} de informalidades")
            if partes:
                mensaje += f" ({', '.join(partes)})"
            mensaje += ". Use «Exportar imagen» para guardarlos."
            sin_espacio = self._servicio.cotas_sin_espacio
            if sin_espacio:
                mensaje += (
                    f" Atención: {_plural(sin_espacio, 'cota', 'cotas')} sin espacio libre "
                    "(pueden tocarse con otras)."
                )
            self._vista.mostrar_estado(mensaje)

        self._ejecutar("No se pudieron generar los croquis", accion)

    def guardar(self, ruta: str | Path | None) -> None:
        if self.estado.figura is None:
            self._vista.mostrar_aviso("Nada que exportar", "Primero genere los croquis.")
            return
        if not ruta:
            return
        figura = self.estado.figura

        def accion() -> None:
            destino = self._servicio.exportar(figura, ruta)
            self._vista.mostrar_estado(f"Imagen guardada en {destino}")
            self._vista.mostrar_exito("Imagen exportada", f"La imagen se guardó en:\n{destino}")

        self._ejecutar("No se pudo exportar la imagen", accion)

    def cerrar(self) -> None:
        self._descartar_figura()
        self.estado = EstadoSesion()

    # ── utilidades ───────────────────────────────────────────────────────────

    def _cargar(self, ruta: str | Path) -> None:
        resumen = self._servicio.cargar(ruta, self._vista.seleccionar_opcion)
        capa = resumen.capa
        self._descartar_figura()
        self.estado.capa = capa
        self.estado.resumen = resumen
        self.estado.dominio_preguntado = set()

        id_sug, pisos_sug = resumen.campo_id_sugerido, resumen.campo_pisos_sugerido
        nota_id = "Detectado automáticamente" if id_sug else "Elíjalo manualmente"
        nota_pisos = "Detectado automáticamente" if pisos_sug else "Opcional"
        uso_sug = resumen.campo_uso_sugerido
        nota_uso = "Detectado automáticamente" if uso_sug else "Opcional"
        self._vista.configurar_campos(
            capa.campos, id_sug, pisos_sug, nota_id, nota_pisos, uso_sug, nota_uso
        )
        self.cambiar_campo_pisos(pisos_sug)
        self._vista.mostrar_informalidades(capa.num_informales, _detalle_informalidades(capa))
        campo_unidad = capa.campo_npn if capa.contar_unidades(capa.campo_npn)[0] else None
        self._vista.configurar_unidad(capa.campos, campo_unidad)
        self.cambiar_campo_unidad(campo_unidad)
        self._ofrecer_dominio(uso_sug, actualizar_resumen=False)
        capa, resumen = self.estado.capa, self.estado.resumen
        self._vista.mostrar_resumen(resumen.filas(), list(capa.avisos))
        self._vista.habilitar_generar(True)
        self._vista.mostrar_estado(
            f"Archivo listo: {_plural(capa.num_poligonos, 'polígono', 'polígonos')}. "
            "Revise los campos y pulse «Generar croquis»."
        )
        self._avisar(capa)

    def _ofrecer_dominio(self, campo: str | None, actualizar_resumen: bool = True) -> None:
        """Pregunta (una vez por campo) si aplicar un dominio a un campo con códigos sin él."""
        capa = self.estado.capa
        if capa is None or campo is None or campo in self.estado.dominio_preguntado:
            return
        codigos = codigos_sin_dominio(capa, campo)
        if not codigos:
            return
        self.estado.dominio_preguntado.add(campo)
        ejemplos = ", ".join(codigos[:5]) + ("…" if len(codigos) > 5 else "")
        try:
            incluido = self._servicio.dominio_uso()
        except CroquisError:
            log.exception("No se pudo leer el dominio de usos incluido")
            incluido = {}
        n = reconocidos(codigos, incluido)
        opcion_incluido = (
            f"Dominio de {NOMBRE_DOMINIO_USO} incluido "
            f"(reconoce {texto_reconocidos(n, len(codigos))})"
        )
        opciones = [opcion_incluido] if n else []
        opciones += [OPCION_DOMINIO_CSV, OPCION_SIN_DOMINIO]
        elegida = self._vista.seleccionar_opcion(
            "Dominio del campo de uso",
            f"La capa no trae el dominio de «{campo}»: tiene códigos ({ejemplos}) y los "
            "croquis mostrarían esos números en lugar de la descripción del uso.\n\n"
            "¿Desea aplicar un dominio?",
            opciones,
        )
        if elegida == opcion_incluido:
            dominio, origen = incluido, f"{NOMBRE_DOMINIO_USO} incluido"
        elif elegida == OPCION_DOMINIO_CSV:
            ruta = self._vista.pedir_archivo_csv()
            if not ruta:
                return
            try:
                dominio, origen = self._servicio.leer_dominio(ruta), Path(ruta).name
            except CroquisError as exc:
                self._vista.mostrar_error("No se pudo leer el dominio", str(exc))
                return
            if not reconocidos(codigos, dominio):
                self._vista.mostrar_error(
                    "Dominio no aplicado",
                    f"«{origen}» no tiene ninguno de los códigos de «{campo}» ({ejemplos}).",
                )
                return
        else:
            return
        capa = aplicar_dominio(capa, campo, dominio, origen)
        self.estado.capa = capa
        if self.estado.resumen is not None:
            self.estado.resumen = dataclasses.replace(self.estado.resumen, capa=capa)
            if actualizar_resumen:
                self._vista.mostrar_resumen(self.estado.resumen.filas(), list(capa.avisos))
        self._descartar_figura()
        self._vista.mostrar_estado(
            f"Dominio aplicado a «{campo}»: {capa.dominios_externos[campo]}."
        )

    def _avisar(self, capa: CapaCargada | None) -> None:
        for oyente in self._oyentes:
            oyente(capa)

    def _descartar_figura(self) -> None:
        if self.estado.figura is not None:
            self._vista.cerrar_figura()
            self.estado.figura = None
            self._vista.habilitar_guardar(False)

    def _ejecutar(self, contexto: str, accion: Callable[[], None]) -> bool:
        """Ejecuta una acción mostrando progreso y traduce las excepciones a
        mensajes para el usuario. Devuelve True si terminó sin errores."""
        self._vista.ocupado(True)
        try:
            accion()
            return True
        except OperacionCanceladaError:
            self._vista.mostrar_estado("Operación cancelada.")
        except CroquisError as exc:
            log.warning("%s: %s", contexto, exc)
            self._vista.mostrar_error(contexto, str(exc))
            self._vista.mostrar_estado(f"{contexto}.")
        except Exception as exc:  # fallo inesperado: se registra la traza completa
            log.exception(contexto)
            self._vista.mostrar_error(
                "Error inesperado",
                f"{contexto}:\n\n{exc}\n\nEl detalle técnico quedó en:\n{ARCHIVO_LOG}",
            )
            self._vista.mostrar_estado(f"{contexto}.")
        finally:
            self._vista.ocupado(False)
        return False
