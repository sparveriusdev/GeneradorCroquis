# ==============================================================================
# Archivo  : src/generador_croquis/rendering/renderizador.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v2.8.0 | 2026-12-17 | Unidades prediales: título «UNIDAD PREDIAL 0001» con
#          |            | predio, torre y piso; leyenda de la referencia según
#          |            | el caso (resto del piso / unidades vecinas).
#   v2.7.0 | 2026-11-20 | Croquis de informalidades: título «Informalidad
#          |            | P001», construcción formal cercana en gris (sin
#          |            | cotas, con su entrada en las convenciones) y la
#          |            | etiqueta del ID fuera de ambas. El encuadre incluye
#          |            | la referencia.
#   v2.6.0 | 2026-11-06 | Convenciones con el uso de cada piso (debajo del
#          |            | piso y su área; usos largos en varias líneas). Con
#          |            | campo de uso, la leyenda aparece aunque haya una
#          |            | sola unidad.
#   v2.5.0 | 2026-11-06 | La etiqueta del ID es una anotación: se coloca
#          |            | fuera del polígono (después de las cotas, en el
#          |            | hueco libre de línea más corta) con línea guía y
#          |            | punto hasta su construcción, y se puede arrastrar en el visor
#          |            | (la línea la sigue). Si no hay hueco, queda adentro.
#   v2.4.0 | 2026-11-05 | Retroalimentación de oficina: todos los pisos con
#          |            | relleno de su color y contornos superiores punteados
#          |            | (sin trazos alternados). Modo «vista_superior» (por
#          |            | defecto: cada zona con el color claro del piso más
#          |            | alto, sin mezclas) o «transparente». La cota común
#          |            | toma el color del piso más alto que tiene ese lado
#          |            | (sin gris ni entrada en la leyenda).
#   v2.3.0 | 2026-11-05 | Según el significado del campo de pisos: con «piso
#          |            | de la unidad», color por piso y leyenda aunque haya
#          |            | una sola unidad. Etiqueta del identificador pequeña,
#          |            | semitransparente y con códigos largos en varias líneas.
#   v2.2.0 | 2026-11-05 | Convenciones (leyenda) por piso con área; color fijo
#          |            | por piso; unidades superpuestas con línea fina y
#          |            | discontinua sin relleno (la de abajo sigue visible);
#          |            | cotas comunes en gris neutro. Coordenadas con
#          |            | decimales automáticos (FormatoCoordenadas).
#   v2.1.0 | 2026-11-05 | Ejes con coordenadas completas a 4 decimales, sin
#          |            | notación científica ni desplazamiento (+4.81e6). El
#          |            | pie de área/perímetro pasa a ser la etiqueta del eje
#          |            | X para no chocar con las coordenadas.
#   v2.0.0 | 2026-11-05 | Acotado en dos fases: primero geometría y escala,
#          |            | luego cotas colocadas sin solapes (Colocador-
#          |            | Etiquetas) medidas en píxeles. Cada cota usa el
#          |            | color de su unidad; los lados comunes a varias
#          |            | unidades con la misma medida se acotan una vez.
#          |            | Vértices principales grandes e intermedios
#          |            | pequeños. Recibe OpcionesAcotado.
#   v1.0.0 | 2026-11-05 | Creación. Migrado desde generar_croquis() y
#          |            | dibujar_poligono_con_cotas(). Cambios: usa
#          |            | matplotlib.figure.Figure (sin pyplot ni estado
#          |            | global, funciona sin pantalla), estilos desde
#          |            | TemaCroquis, un método por responsabilidad y
#          |            | protocolo Renderizador para poder sustituirlo.
#          |            | La exportación conserva el tamaño original de la
#          |            | figura aunque la vista previa se redimensione.
# ==============================================================================
"""Renderizado de construcciones a figuras de matplotlib."""

from __future__ import annotations

import logging
import math
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from weakref import WeakKeyDictionary

from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.text import Annotation, Text
from matplotlib.ticker import MaxNLocator
from shapely.ops import unary_union

from generador_croquis.config import ParametrosCotas, TemaCroquis
from generador_croquis.domain.models import (
    Construccion,
    GrupoPiso,
    Lado,
    OpcionesAcotado,
    texto_piso,
)
from generador_croquis.rendering.colocacion import ColocadorEtiquetas
from generador_croquis.rendering.coordenadas import FormatoCoordenadas
from generador_croquis.services.geometria import calcular_lados, poligonos_de

log = logging.getLogger(__name__)


class Renderizador(Protocol):
    """Contrato de cualquier motor de dibujo de croquis."""

    def renderizar(
        self, construcciones: Sequence[Construccion], opciones: OpcionesAcotado | None = None
    ) -> Figure: ...

    def exportar(self, figura: Figure, ruta: Path) -> None: ...


@dataclass
class _CotaPendiente:
    lado: Lado
    color: str


def partir(texto: str, maximo: int) -> str:
    """Parte códigos largos en líneas de ``maximo`` caracteres sin perder ninguno.

    No se abrevia: en códigos catastrales la parte que distingue unidades suele estar
    en el medio (``0573601…0000000`` sería igual para varias unidades).
    """
    return "\n".join(texto[i : i + maximo] for i in range(0, len(texto), maximo)) or texto


def _solapa(a, b, minimo: float = 0.01) -> bool:
    """True si ``a`` y ``b`` se superponen en más del 1 % del área de ``a``."""
    try:
        return a.intersection(b).area > minimo * a.area
    except Exception:  # geometrías inválidas: se tratan como no superpuestas
        return False


class RenderizadorMatplotlib:
    """Dibuja una cuadrícula con un croquis acotado por construcción."""

    def __init__(self, tema: TemaCroquis | None = None, cotas: ParametrosCotas | None = None):
        self._tema = tema or TemaCroquis()
        self._cotas = cotas or ParametrosCotas()
        self._tamanos: WeakKeyDictionary[Figure, tuple[float, ...]] = WeakKeyDictionary()
        # Etiqueta del ID -> (su construcción, punto donde acaba la línea guía).
        self._anclas: WeakKeyDictionary[Annotation, tuple[Construccion, Line2D]] = (
            WeakKeyDictionary()
        )
        self.cotas_sin_espacio = 0  # informe de la última figura

    # ── API pública ──────────────────────────────────────────────────────────

    def renderizar(
        self, construcciones: Sequence[Construccion], opciones: OpcionesAcotado | None = None
    ) -> Figure:
        if not construcciones:
            raise ValueError("No hay construcciones para dibujar.")
        opciones = opciones or OpcionesAcotado(tolerancia=self._cotas.tolerancia_principales)
        t = self._tema
        n = len(construcciones)
        cols = max(1, math.ceil(math.sqrt(n)))
        filas = max(1, math.ceil(n / cols))
        lado = t.tamano_subplot_pulgadas

        fig = Figure(figsize=(max(12, cols * lado), max(8, filas * lado)), facecolor=t.fondo)
        FigureCanvasAgg(fig)  # da un renderer para medir textos, aun sin ventana
        fig.suptitle(t.titulo, fontsize=18, fontweight="bold", color=t.color_titulo, y=0.98)
        ejes = fig.subplots(filas, cols, squeeze=False).ravel()
        # El motor "tight" recalcula márgenes en cada dibujo (p. ej. al redimensionar).
        fig.set_layout_engine("tight", rect=(0, 0.02, 1, 0.96))

        # Fase 1: geometría, etiqueta del ID y escala de cada croquis.
        pendientes: list[tuple[Axes, Annotation | None, list[_CotaPendiente]]] = []
        for ax, construccion in zip(ejes, construcciones, strict=False):
            pendientes.append((ax, *self._dibujar_construccion(ax, construccion, opciones)))
        for ax in ejes[n:]:
            ax.axis("off")

        # Fase 2: con la disposición definitiva, colocar las cotas sin solapes y luego la
        # etiqueta del ID fuera del polígono (las cotas tienen prioridad junto a sus lados).
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        self.cotas_sin_espacio = 0
        for ax, etiqueta_id, cotas in pendientes:
            colocador = ColocadorEtiquetas(
                ax, renderer, self._cotas.separacion_px, self._cotas.anillos
            )
            for cota in cotas:
                colocador.colocar(cota.lado, self._crear_texto(ax, cota))
            self.cotas_sin_espacio += colocador.sin_espacio
            if etiqueta_id is not None:
                c, ancla = self._anclas[etiqueta_id]
                referencia = unary_union(list(c.referencia)) if c.referencia else None
                if colocador.colocar_fuera(etiqueta_id, c.union, referencia):
                    ancla.set_data([etiqueta_id.xy[0]], [etiqueta_id.xy[1]])
                else:
                    log.info("La etiqueta %r queda dentro del polígono", etiqueta_id.get_text())
        if self.cotas_sin_espacio:
            log.warning("%d cotas no encontraron un espacio libre", self.cotas_sin_espacio)

        self._tamanos[fig] = tuple(fig.get_size_inches())
        return fig

    def exportar(self, figura: Figure, ruta: Path) -> None:
        """Exporta siempre con el tamaño original, aunque la vista previa lo haya cambiado."""
        actual = tuple(figura.get_size_inches())
        figura.set_size_inches(self._tamanos.get(figura, actual), forward=False)
        try:
            figura.savefig(
                ruta,
                dpi=self._tema.dpi_exportacion,
                bbox_inches="tight",
                facecolor=self._tema.fondo,
                edgecolor="none",
            )
        finally:
            figura.set_size_inches(actual, forward=False)

    # ── piezas internas ──────────────────────────────────────────────────────

    def _dibujar_construccion(
        self, ax: Axes, c: Construccion, opciones: OpcionesAcotado
    ) -> tuple[Annotation | None, list[_CotaPendiente]]:
        if not c.partes:
            ax.axis("off")
            return None, []
        cotas: list[_CotaPendiente] = []
        self._dibujar_referencia(ax, c)
        colores = self._colores_por_parte(c)
        encima = self._encima_por_parte(c)
        niveles = {i: g.orden for g in c.grupos_por_piso() for i in g.indices}
        for i, parte in enumerate(c.partes):
            borde, relleno = colores[i]
            for lado in self._dibujar_parte(
                ax, parte, relleno, borde, opciones, encima[i], niveles[i]
            ):
                comun = next(
                    (
                        otra
                        for otra in cotas
                        if lado.coincide_con(otra.lado, self._cotas.tolerancia_lado_comun)
                    ),
                    None,
                )
                if comun is None:
                    cotas.append(_CotaPendiente(lado, borde))
                else:  # lado de varias unidades: una sola cota, con el color del piso más alto
                    comun.color = borde  # (las partes llegan de abajo hacia arriba)
        if c.num_partes > 1 or c.pisos_por_ubicacion or c.con_uso or c.referencia:
            self._dibujar_convenciones(ax, c, colores, encima, cotas)
        etiqueta = self._dibujar_etiqueta(ax, c)
        self._configurar_ejes(ax, c)
        return etiqueta, cotas

    def _dibujar_referencia(self, ax: Axes, c: Construccion) -> None:
        """Contexto (formal cercana, resto del piso…): en gris, debajo de todo y sin cotas."""
        t = self._tema
        for poly in c.referencia:
            for parte in poligonos_de(poly):
                xs, ys = parte.exterior.xy
                ax.fill(xs, ys, color=t.relleno_referencia, linewidth=0, zorder=0.5)
                ax.plot(xs, ys, color=t.color_referencia, linewidth=1.0, zorder=0.6)

    def _colores_por_parte(self, c: Construccion) -> list[tuple[str, str]]:
        """(borde, relleno) de cada parte: fijo por piso (piso 1 siempre el primer color).

        Con una sola unidad se usa el primer color: el campo de pisos puede ser el número
        total de pisos (p. ej. NUMERO_PISOS) y no el piso donde está la unidad.
        """
        t = self._tema
        colores: list[tuple[str, str]] = [("", "")] * c.num_partes
        for grupo in c.grupos_por_piso():
            # Piso de la unidad: color fijo por nivel (piso 1 azul, piso 2 verde…).
            # Total de pisos o sin pisos: colores por orden (una sola unidad, el primero).
            por_piso = c.pisos_por_ubicacion and grupo.piso is not None
            # Los sótanos (< 0) toman la paleta desde el final: no repiten el color del piso 1.
            indice = (grupo.piso - 1 + (grupo.piso < 0)) if por_piso else (grupo.orden - 1)
            par = (
                t.paleta_borde[indice % len(t.paleta_borde)],
                t.paleta_relleno[indice % len(t.paleta_relleno)],
            )
            for i in grupo.indices:
                colores[i] = par
        return colores

    def _encima_por_parte(self, c: Construccion) -> list[bool]:
        """True para las partes que están encima de otra de un piso inferior."""
        grupos = c.grupos_por_piso()
        orden = {i: g.orden for g in grupos for i in g.indices}
        return [
            any(
                _solapa(c.partes[i], c.partes[j])
                for j in range(c.num_partes)
                if orden[j] < orden[i]
            )
            for i in range(c.num_partes)
        ]

    def _relleno(self, color: str) -> tuple[tuple[float, ...], float]:
        """Color y opacidad del relleno según el modo de superposición."""
        t = self._tema
        if t.modo_superposicion == "vista_superior":
            # Tono claro y opaco: cada zona muestra el piso más alto, sin mezclar colores.
            r, g, b, _ = to_rgba(color)
            claro = t.claridad_vista_superior
            return (r + (1 - r) * claro, g + (1 - g) * claro, b + (1 - b) * claro, 1.0), 1.0
        return to_rgba(color), t.alfa_relleno

    def _texto_convencion(self, grupo: GrupoPiso) -> str:
        """«Piso 1 · 120.00 m²» y debajo sus usos, partidos si son largos."""
        lineas = [grupo.etiqueta]
        for uso in grupo.usos:
            lineas.extend(textwrap.wrap(uso, self._tema.largo_maximo_uso) or [uso])
        return "\n".join(lineas)

    def _dibujar_convenciones(
        self,
        ax: Axes,
        c: Construccion,
        colores: list[tuple[str, str]],
        encima: list[bool],
        cotas: list[_CotaPendiente],
    ) -> None:
        t = self._tema
        elementos = []
        for grupo in c.grupos_por_piso():
            borde, relleno = colores[grupo.indices[0]]
            superior = encima[grupo.indices[0]]
            color, alfa = self._relleno(relleno)
            elementos.append(
                Patch(
                    facecolor=to_rgba(color, min(alfa * 2, 1.0)),
                    edgecolor=borde,
                    linewidth=t.ancho_borde_superior if superior else t.ancho_borde,
                    linestyle=t.estilo_superior if superior else "-",
                    label=self._texto_convencion(grupo),
                )
            )
        if c.referencia:
            elementos.append(
                Patch(
                    facecolor=t.relleno_referencia,
                    edgecolor=t.color_referencia,
                    linewidth=1.0,
                    label=f"{c.texto_referencia}\n(sin cotas)",
                )
            )
        leyenda = ax.legend(
            handles=elementos,
            title="Convenciones",
            loc="upper left",
            bbox_to_anchor=(1.02, 1.0),
            borderaxespad=0,
            fontsize=7,
            title_fontsize=7.5,
            frameon=True,
            facecolor="white",
            edgecolor=t.color_ejes,
            handlelength=2.4,
        )
        leyenda.get_title().set_fontweight("bold")

    def _dibujar_parte(
        self,
        ax: Axes,
        geom,
        color_relleno: str,
        color_borde: str,
        opciones: OpcionesAcotado,
        encima: bool = False,
        nivel: int = 1,
    ) -> list[Lado]:
        """Dibuja una parte con el relleno de su color. Si está encima de otra de un piso
        inferior, su contorno es punteado para que el de abajo siga distinguiéndose."""
        t = self._tema
        ancho = t.ancho_borde_superior if encima else t.ancho_borde
        estilo = t.estilo_superior if encima else "-"
        color, alfa = self._relleno(color_relleno)
        lados: list[Lado] = []
        for poly in poligonos_de(geom):
            xs, ys = poly.exterior.xy
            # Rellenos de abajo hacia arriba; todos los contornos quedan por encima.
            ax.fill(xs, ys, color=color, alpha=alfa, linewidth=0, zorder=1 + nivel * 0.01)
            (contorno,) = ax.plot(
                xs,
                ys,
                color=color_borde,
                linewidth=ancho,
                linestyle=estilo,
                zorder=3 if encima else 2,
            )
            contorno.set_dash_capstyle("round")
            for hueco in poly.interiors:  # patios, vacíos interiores
                hx, hy = hueco.xy
                ax.plot(hx, hy, color=color_borde, linewidth=1.0, linestyle="--", zorder=2)
            lados_poly = calcular_lados(poly, opciones, self._cotas)
            ax.plot(
                xs[:-1],
                ys[:-1],
                "o",
                color=color_borde,
                alpha=0.6,
                markersize=t.tamano_vertice_intermedio,
                zorder=3,
            )
            principales = [lado.inicio for lado in lados_poly]
            if principales:
                px, py = zip(*principales, strict=True)
                tamano = t.tamano_vertice * (0.75 if encima else 1.0)
                ax.plot(px, py, "o", color=color_borde, markersize=tamano, zorder=4)
            lados.extend(lados_poly)
        return lados

    def _crear_texto(self, ax: Axes, cota: _CotaPendiente) -> Text:
        texto = ax.text(
            *cota.lado.punto(0.5),
            cota.lado.texto,
            fontsize=self._tema.tamano_fuente_cota,
            fontweight="bold",
            color=cota.color,
            ha="center",
            va="center",
            rotation_mode="anchor",
            bbox={
                "boxstyle": "round,pad=0.15",
                "facecolor": "white",
                "edgecolor": cota.color,
                "alpha": 0.92,
                "linewidth": 0.6,
            },
            zorder=6,
            gid="cota",
        )
        texto.set_in_layout(False)  # no debe alterar los márgenes ya calculados
        return texto

    def _dibujar_etiqueta(self, ax: Axes, c: Construccion) -> Annotation:
        """Etiqueta del ID con línea guía hasta un punto interior de la construcción.

        Nace en ese punto; la fase 2 la lleva afuera. Es arrastrable: en el visor el usuario
        puede moverla y la línea guía la sigue (``Guardar imagen`` conserva la posición).
        """
        t = self._tema
        punto = c.union.representative_point()  # siempre dentro de la figura
        texto = partir(c.identificador, t.largo_maximo_etiqueta)
        if c.pisos is not None:
            texto += f"\n{c.descripcion_pisos}"
        (ancla,) = ax.plot(
            punto.x,
            punto.y,
            marker="o",
            markersize=t.tamano_punto_etiqueta,
            color=t.color_etiqueta_borde,
            zorder=6,
        )
        ancla.set_in_layout(False)
        etiqueta = ax.annotate(
            texto,
            xy=(punto.x, punto.y),
            xytext=(punto.x, punto.y),
            ha="center",
            va="center",
            fontsize=t.tamano_fuente_etiqueta,
            fontweight="bold",
            color=t.color_titulo,
            bbox={
                "boxstyle": "round,pad=0.25",
                "facecolor": t.color_etiqueta_fondo,
                "edgecolor": t.color_etiqueta_borde,
                "alpha": t.alfa_etiqueta,
                "linewidth": 0.6,
            },
            arrowprops={
                "arrowstyle": "-",
                "color": t.color_etiqueta_borde,
                "linewidth": 0.8,
                "shrinkA": 0,
                "shrinkB": 0,
            },
            zorder=7,
            gid="etiqueta_id",
        )
        etiqueta.set_in_layout(False)
        etiqueta.draggable(True)
        self._anclas[etiqueta] = (c, ancla)
        return etiqueta

    def _configurar_ejes(self, ax: Axes, c: Construccion) -> None:
        t = self._tema
        titulo = [] if c.unidad else [f"Construcción: {c.identificador}"]
        if c.unidad:
            if c.unidad.terreno:
                titulo.append(f"Predio {c.unidad.terreno}")
            if c.unidad.torre:
                titulo.append(f"Torre {c.unidad.torre}")
            if c.pisos is None and c.unidad.piso:  # sin campo de pisos: el del NPN
                titulo.append(texto_piso(c.unidad.piso))
        if c.pisos is not None:
            titulo.append(c.descripcion_pisos)
        if c.num_partes > 1:
            titulo.append(f"{c.num_partes} partes")
        texto_titulo = "  |  ".join(titulo)
        if c.es_informal:  # en su propia línea: el título no se sale del croquis
            texto_titulo = f"INFORMALIDAD {c.predio_informal}\n{texto_titulo}"
        elif c.unidad:
            texto_titulo = f"UNIDAD PREDIAL {c.identificador}\n{texto_titulo}".rstrip()
        ax.set_title(
            texto_titulo,
            fontsize=9,
            fontweight="bold",
            color=t.color_etiqueta_borde if c.es_informal else t.color_subtitulo,
            pad=8,
        )
        # El pie va como etiqueta del eje X: el ajuste automático lo deja bajo las coordenadas.
        ax.set_xlabel(
            f"Área total: {c.area_total:.2f} m²  |  Perímetro total: {c.perimetro_total:.2f} m",
            fontsize=7,
            color=t.color_pie,
            style="italic",
            labelpad=6,
        )

        ax.set_aspect("equal")
        ax.grid(True, alpha=0.2, linestyle="--")
        ax.tick_params(labelsize=6, colors=t.color_ejes)
        # Coordenadas completas y solo los decimales necesarios (sin «+4.81e6»).
        for eje in (ax.xaxis, ax.yaxis):
            eje.set_major_formatter(FormatoCoordenadas(t.maximo_decimales_coordenadas))
            # Pasos 1-2-5: con metros las marcas caen en valores redondos.
            eje.set_major_locator(MaxNLocator(nbins=t.marcas_eje, steps=[1, 2, 5, 10]))
        ax.tick_params(axis="x", labelrotation=30)

        minx, miny, maxx, maxy = c.extension.bounds
        mx = max((maxx - minx) * t.margen_relativo, t.margen_minimo)
        my = max((maxy - miny) * t.margen_relativo, t.margen_minimo)
        ax.set_xlim(minx - mx, maxx + mx)
        ax.set_ylim(miny - my, maxy + my)
