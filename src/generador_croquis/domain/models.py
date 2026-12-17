# ==============================================================================
# Archivo  : src/generador_croquis/domain/models.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.10.0 | 2026-12-17 | Propiedad horizontal: CapaCargada.unidades() (por
#           |            | polígono) y su conteo; Construccion.unidad y texto
#           |            | de la referencia; SeleccionCampos.campo_unidad y
#           |            | por_unidad; motivo de los polígonos sueltos del lote.
#           |            | texto_piso(): «Sótano 1» para los niveles negativos.
#   v1.9.0 | 2026-12-04 | CapaCargada.dominios_externos (campo → origen del
#          |            | dominio aplicado por el usuario); ResumenCapa lo
#          |            | muestra y abrevia la lista de predios informales.
#   v1.8.0 | 2026-12-04 | Lote (pestaña «Masivo»): OrigenCapa y PasoSeleccion
#          |            | (cómo se abrió la capa, para leer otra capa del
#          |            | mismo archivo), CapaCargada.origen, GrupoLote y
#          |            | ResultadoLote.
#   v1.7.0 | 2026-11-20 | Informalidades (posición 22 del NPN = 2):
#          |            | CapaCargada.campo_npn, predios_informales, claves()
#          |            | y conteo con o sin informalidades; Construccion
#          |            | .predio_informal y .referencia (construcción
#          |            | formal en gris); SeleccionCampos.incluir_informales;
#          |            | ResumenCapa muestra las informalidades.
#   v1.6.0 | 2026-11-06 | Uso de cada unidad: SeleccionCampos.campo_uso,
#          |            | Construccion.usos_partes, GrupoPiso.usos;
#          |            | CapaCargada guarda los dominios codificados y
#          |            | traduce códigos a descripciones (texto_valor).
#          |            | ResumenCapa sugiere el campo de uso.
#   v1.5.0 | 2026-11-05 | SignificadoPisos (piso de la unidad / total de
#          |            | pisos) en SeleccionCampos, Construccion y GrupoPiso:
#          |            | textos «Piso 2» o «2 pisos» según el caso.
#   v1.4.0 | 2026-11-05 | Construccion guarda el piso de cada parte
#          |            | (pisos_partes) y agrupa las partes por piso para la
#          |            | leyenda (GrupoPiso).
#   v1.3.1 | 2026-11-05 | ResumenCapa.filas() acepta el campo de agrupación
#          |            | elegido y abrevia la lista de columnas.
#   v1.3.0 | 2026-11-05 | Lado reemplaza a Cota: guarda extremos, longitud
#          |            | (suma de tramos), normal exterior y vértices
#          |            | intermedios; la posición de la etiqueta la decide
#          |            | el renderizador. Nuevo OpcionesAcotado (validado).
#   v1.2.0 | 2026-11-05 | ResumenCapa.filas() reemplaza a como_texto(): la
#          |            | vista presenta el resumen como tabla.
#   v1.1.0 | 2026-11-05 | Añade InfoRelease, Descarga y ResultadoActualizacion
#          |            | para la comprobación de nuevas versiones.
#   v1.0.0 | 2026-11-05 | Creación. Modelo de datos explícito (Cota,
#          |            | Construccion, CapaCargada, ResumenCapa,
#          |            | SeleccionCampos) que reemplaza los diccionarios y
#          |            | variables sueltas de generador_v1.py.
# ==============================================================================
"""Entidades del dominio. Inmutables y sin dependencias de interfaz gráfica."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

from generador_croquis.config import ID_VACIO, TOLERANCIA_MAXIMA, TOLERANCIA_PRINCIPALES
from generador_croquis.domain.exceptions import OpcionInvalidaError
from generador_croquis.domain.npn import (
    UnidadPredial,
    es_npn,
    predio_informal,
    unidad_por_numero,
    unidad_predial,
)
from generador_croquis.domain.version import Version

if TYPE_CHECKING:
    import geopandas as gpd
    from shapely.geometry.base import BaseGeometry

Punto = tuple[float, float]


class SignificadoPisos(StrEnum):
    """Qué indica el campo de pisos de cada polígono."""

    UBICACION = "ubicacion"  # piso donde está la unidad (p. ej. PLANTA_UBICACION)
    TOTAL = "total"  # número total de pisos de la construcción (p. ej. NUMERO_PISOS)


def texto_piso(nivel: int) -> str:
    """«Piso 2», o «Sótano 1» para el nivel -1."""
    return f"Sótano {-nivel}" if nivel < 0 else f"Piso {nivel}"


def _texto_pisos(valor: int, significado: SignificadoPisos) -> str:
    if significado is SignificadoPisos.UBICACION:
        return texto_piso(valor)
    return f"{valor} piso{'s' if valor != 1 else ''}"


@dataclass(frozen=True)
class Lado:
    """Lado acotable de un polígono, entre dos vértices principales.

    ``longitud`` es la suma de los tramos del borde entre ``inicio`` y ``fin``
    (incluye los vértices intermedios), así la suma de los lados coincide con
    el perímetro. ``normal`` es el vector unitario que apunta hacia afuera.
    """

    inicio: Punto
    fin: Punto
    longitud: float
    normal: Punto
    intermedios: int = 0

    @property
    def texto(self) -> str:
        return f"{self.longitud:.2f} m"

    def punto(self, fraccion: float) -> Punto:
        """Punto sobre la recta inicio-fin (0 = inicio, 1 = fin)."""
        return (
            self.inicio[0] + (self.fin[0] - self.inicio[0]) * fraccion,
            self.inicio[1] + (self.fin[1] - self.inicio[1]) * fraccion,
        )

    def coincide_con(self, otro: Lado, tolerancia: float) -> bool:
        """Mismo segmento (en cualquier sentido) y misma medida mostrada."""
        if self.texto != otro.texto:
            return False

        def cerca(a: Punto, b: Punto) -> bool:
            return abs(a[0] - b[0]) <= tolerancia and abs(a[1] - b[1]) <= tolerancia

        return (cerca(self.inicio, otro.inicio) and cerca(self.fin, otro.fin)) or (
            cerca(self.inicio, otro.fin) and cerca(self.fin, otro.inicio)
        )


@dataclass(frozen=True)
class OpcionesAcotado:
    """Cómo acotar: todos los vértices o solo los principales."""

    solo_principales: bool = True
    tolerancia: float = TOLERANCIA_PRINCIPALES

    def __post_init__(self) -> None:
        if not 0 <= self.tolerancia <= TOLERANCIA_MAXIMA:
            raise OpcionInvalidaError(
                f"La tolerancia debe estar entre 0 y {TOLERANCIA_MAXIMA:g} m."
            )


@dataclass(frozen=True)
class Construccion:
    """Una construcción: uno o más polígonos que comparten identificador."""

    identificador: str
    partes: tuple[Polygon | MultiPolygon, ...]
    pisos: int | None = None
    # Piso de cada parte (mismo orden que ``partes``); vacío si no se conoce.
    pisos_partes: tuple[int | None, ...] = ()
    significado_pisos: SignificadoPisos = SignificadoPisos.TOTAL
    # Uso de cada parte (mismo orden que ``partes``), ya en texto legible; vacío si no hay.
    usos_partes: tuple[str | None, ...] = ()
    # Informalidad: número de su predio (p. ej. «P001»); None = construcción formal.
    predio_informal: str | None = None
    # Lo que se dibuja en gris como referencia, sin cotas: la construcción formal cercana a
    # una informalidad o el resto del piso de una unidad predial.
    referencia: tuple[Polygon | MultiPolygon, ...] = ()
    # Unidad predial (propiedad horizontal o condominio); None = construcción completa.
    unidad: UnidadPredial | None = None

    @property
    def es_informal(self) -> bool:
        return self.predio_informal is not None

    @property
    def es_unidad(self) -> bool:
        return self.unidad is not None

    @property
    def texto_referencia(self) -> str:
        """Qué es lo dibujado en gris, para la leyenda."""
        if self.unidad is None:
            return "Formal de referencia"
        return "Unidades vecinas" if self.unidad.condominio else "Resto del piso"

    @property
    def con_uso(self) -> bool:
        return any(u for u in self.usos_partes)

    def uso_de(self, indice: int) -> str | None:
        return self.usos_partes[indice] if self.usos_partes else None

    def _usos(self, indices: tuple[int, ...]) -> tuple[str, ...]:
        """Usos distintos de esas partes, en orden de aparición."""
        return tuple(dict.fromkeys(u for i in indices if (u := self.uso_de(i))))

    @property
    def pisos_por_ubicacion(self) -> bool:
        """True si los pisos indican en qué nivel está cada unidad (color y leyenda por piso)."""
        return self.significado_pisos is SignificadoPisos.UBICACION and any(
            p is not None for p in self.pisos_partes
        )

    def __post_init__(self) -> None:
        if self.pisos_partes and len(self.pisos_partes) != len(self.partes):
            raise ValueError("pisos_partes debe tener un valor por cada parte")
        if self.usos_partes and len(self.usos_partes) != len(self.partes):
            raise ValueError("usos_partes debe tener un valor por cada parte")

    @property
    def num_partes(self) -> int:
        return len(self.partes)

    def piso_de(self, indice: int) -> int | None:
        return self.pisos_partes[indice] if self.pisos_partes else None

    def grupos_por_piso(self) -> list[GrupoPiso]:
        """Partes agrupadas por piso (de abajo hacia arriba), para la leyenda.

        Sin información de pisos, cada parte es su propio grupo («Unidad N»).
        """
        if not any(p is not None for p in self.pisos_partes):
            return [
                GrupoPiso(None, (i,), self.partes[i].area, i + 1, usos=self._usos((i,)))
                for i in range(self.num_partes)
            ]
        grupos: dict[int | None, list[int]] = {}
        for i in range(self.num_partes):
            grupos.setdefault(self.piso_de(i), []).append(i)
        orden = sorted(grupos, key=lambda p: (p is None, p if p is not None else 0))
        return [
            GrupoPiso(
                piso,
                tuple(grupos[piso]),
                sum(self.partes[i].area for i in grupos[piso]),
                n + 1,
                self.significado_pisos,
                self._usos(tuple(grupos[piso])),
            )
            for n, piso in enumerate(orden)
        ]

    @property
    def area_total(self) -> float:
        return sum(p.area for p in self.partes)

    @property
    def perimetro_total(self) -> float:
        return sum(p.length for p in self.partes)

    @cached_property
    def union(self) -> BaseGeometry:
        return unary_union(list(self.partes))

    @cached_property
    def extension(self) -> BaseGeometry:
        """Todo lo que se dibuja: la construcción y su referencia."""
        return unary_union([*self.partes, *self.referencia])

    @property
    def descripcion_pisos(self) -> str | None:
        """«3 pisos» (total) o «Piso 2» / «Pisos 1, 2» (ubicación de las unidades)."""
        if self.pisos is None:
            return None
        if not self.pisos_por_ubicacion:
            return _texto_pisos(self.pisos, SignificadoPisos.TOTAL)
        niveles = sorted({p for p in self.pisos_partes if p is not None})
        if len(niveles) == 1:
            return _texto_pisos(niveles[0], SignificadoPisos.UBICACION)
        if niveles[0] < 0:
            return ", ".join(texto_piso(n) for n in niveles)
        return "Pisos " + ", ".join(str(n) for n in niveles)


@dataclass(frozen=True)
class GrupoPiso:
    """Partes de una construcción que están en el mismo piso."""

    piso: int | None
    indices: tuple[int, ...]
    area: float
    orden: int  # posición 1, 2, 3… de abajo hacia arriba
    significado: SignificadoPisos = SignificadoPisos.UBICACION
    usos: tuple[str, ...] = ()  # usos distintos de sus unidades (ya legibles)

    @property
    def etiqueta(self) -> str:
        if self.piso is None:
            nombre = f"Unidad {self.orden}"
        else:
            nombre = _texto_pisos(self.piso, self.significado)
        unidades = f" ({len(self.indices)} unidades)" if len(self.indices) > 1 else ""
        return f"{nombre} · {self.area:.2f} m²{unidades}"


@dataclass(frozen=True)
class SeleccionCampos:
    """Campos de la capa elegidos por el usuario: agrupación, pisos y uso."""

    campo_id: str | None = None
    campo_pisos: str | None = None
    significado_pisos: SignificadoPisos = SignificadoPisos.TOTAL
    campo_uso: str | None = None
    # Croquis adicional para cada informalidad (si no, las informalidades no se dibujan).
    incluir_informales: bool = False
    # Campo con la unidad predial: un NPN o un campo que solo trae su número.
    campo_unidad: str | None = None
    por_unidad: bool = False  # un croquis por unidad predial

    @property
    def unidad_activa(self) -> str | None:
        """Campo de la unidad predial si se pidió un croquis por unidad."""
        return self.campo_unidad if self.por_unidad else None


def codigo_texto(valor: object) -> str | None:
    """Valor de un atributo como texto: ``11.0`` → ``"11"``; vacío o nulo → None."""
    if valor is None:
        return None
    if isinstance(valor, float):
        if math.isnan(valor):
            return None
        if valor.is_integer():
            return str(int(valor))
    try:  # pandas.NA y similares
        if valor != valor:  # NaN no es igual a sí mismo
            return None
    except (TypeError, ValueError):
        return None
    texto = str(valor).strip()
    return texto or None


@dataclass(frozen=True)
class PasoSeleccion:
    """Una elección hecha al abrir el archivo (contenido del .zip, capa de la GDB…)."""

    titulo: str
    opciones: tuple[str, ...]
    respuesta: str


@dataclass(frozen=True)
class OrigenCapa:
    """De dónde salió una capa: ruta y elecciones, para volver a abrir el mismo archivo."""

    ruta: Path
    pasos: tuple[PasoSeleccion, ...] = ()


@dataclass(frozen=True)
class CapaCargada:
    """Capa de polígonos lista para procesar (limpia y en unidades métricas)."""

    gdf: gpd.GeoDataFrame
    nombre: str
    avisos: tuple[str, ...] = field(default_factory=tuple)
    # Dominios codificados de la fuente: campo → (código → descripción).
    dominios: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    # Campo con el número predial nacional (NPN): de él salen las informalidades.
    campo_npn: str | None = None
    # Cómo se abrió (lo usa el lote para leer la capa de agrupación del mismo archivo).
    origen: OrigenCapa | None = None
    # Dominios que no venían en el archivo y aplicó el usuario: campo → origen (p. ej. un CSV).
    dominios_externos: Mapping[str, str] = field(default_factory=dict)

    @cached_property
    def predios_informales(self) -> pd.Series:
        """Por polígono, el número del predio informal (p. ej. «P001») o None si es formal."""
        valores = (
            self.gdf[self.campo_npn]
            if self.campo_npn in self.gdf.columns
            else [None] * len(self.gdf)
        )
        return pd.Series([predio_informal(v) for v in valores], index=self.gdf.index, dtype=object)

    @property
    def num_informales(self) -> int:
        return int(self.predios_informales.notna().sum())

    @property
    def nombres_predios_informales(self) -> list[str]:
        return sorted(self.predios_informales.dropna().unique())

    def unidades(self, campo: str | None) -> pd.Series:
        """Por polígono, su UnidadPredial (unidad o zona común) o None si no es de PH.

        ``campo`` puede ser un NPN o un campo que solo trae el número de la unidad. Un predio
        sin ninguna unidad numerada se dibuja como cualquier construcción.
        """
        cache = self.__dict__.setdefault("_unidades", {})  # se consulta por cada imagen del lote
        if campo in cache:
            return cache[campo]
        indice = self.gdf.index
        if not campo or campo not in self.gdf.columns:
            valores: list[UnidadPredial | None] = [None] * len(indice)
        else:
            columna = self.gdf[campo]
            con_valor = columna.dropna()
            if len(con_valor) and con_valor.map(es_npn).mean() >= 0.5:
                valores = [unidad_predial(v) for v in columna]
            else:
                npns = (
                    self.gdf[self.campo_npn]
                    if self.campo_npn in self.gdf.columns
                    else [None] * len(indice)
                )
                valores = [
                    unidad_por_numero(codigo_texto(v), n)
                    for v, n in zip(columna, npns, strict=True)
                ]
            con_unidades = {u.predio for u in valores if u and not u.es_comun}
            valores = [u if u and u.predio in con_unidades else None for u in valores]
        cache[campo] = pd.Series(valores, index=indice, dtype=object)
        return cache[campo]

    def contar_unidades(self, campo: str | None) -> tuple[int, int]:
        """(unidades prediales, polígonos de zonas comunes)."""
        unidades = self.unidades(campo).dropna()
        return (
            len({u.codigo for u in unidades if not u.es_comun}),
            sum(u.es_comun for u in unidades),
        )

    def claves(self, campo_id: str | None) -> pd.Series:
        """Clave de agrupación de cada polígono: su identificador, o su posición si no hay."""
        if campo_id and campo_id in self.gdf.columns:
            return self.gdf[campo_id].astype("string").fillna(ID_VACIO)
        return pd.Series([str(i) for i in range(len(self.gdf))], index=self.gdf.index)

    def texto_valor(self, campo: str, valor: object) -> str | None:
        """Texto legible de un valor: la descripción del dominio si existe, si no el valor."""
        codigo = codigo_texto(valor)
        if codigo is None:
            return None
        return self.dominios.get(campo, {}).get(codigo, codigo)

    @property
    def campos(self) -> list[str]:
        geom = self.gdf.geometry.name
        return [c for c in self.gdf.columns if c != geom]

    @property
    def num_poligonos(self) -> int:
        return len(self.gdf)

    def contar_construcciones(
        self, campo_id: str | None, informales: bool = True, campo_unidad: str | None = None
    ) -> int:
        """Croquis que se dibujarán: formales y, si se piden, informales (por separado).

        Con ``campo_unidad``, las construcciones en propiedad horizontal cuentan por unidad.
        """
        tabla = pd.DataFrame(
            {"predio": self.predios_informales.fillna(""), "clave": self.claves(campo_id)}
        )[self.unidades(campo_unidad).isna()]
        if not informales:
            tabla = tabla[tabla["predio"] == ""]
        return len(tabla.drop_duplicates()) + self.contar_unidades(campo_unidad)[0]


@dataclass(frozen=True)
class ResumenCapa:
    """Información descriptiva de una capa cargada y los campos sugeridos."""

    capa: CapaCargada
    campo_id_sugerido: str | None
    campo_pisos_sugerido: str | None
    campo_uso_sugerido: str | None = None

    COLUMNAS_VISIBLES = 6
    PREDIOS_VISIBLES = 5

    @property
    def num_construcciones(self) -> int:
        return self.capa.contar_construcciones(self.campo_id_sugerido)

    def filas(
        self, campo_id: str | None = None, usar_sugerido: bool = True
    ) -> list[tuple[str, str]]:
        """Datos principales de la capa como pares (etiqueta, valor).

        Por defecto describe la agrupación sugerida; con ``usar_sugerido=False``,
        la del ``campo_id`` indicado (``None`` = un croquis por polígono).
        """
        capa = self.capa
        campo = self.campo_id_sugerido if usar_sugerido else campo_id
        formales = capa.contar_construcciones(campo, informales=False)
        if campo:
            construcciones = f"{formales} (agrupadas por «{campo}»)"
        else:
            construcciones = f"{formales} (un croquis por polígono)"
        crs = capa.gdf.crs
        campos = capa.campos
        columnas = ", ".join(campos[: self.COLUMNAS_VISIBLES])
        if len(campos) > self.COLUMNAS_VISIBLES:
            columnas += f" y {len(campos) - self.COLUMNAS_VISIBLES} más"
        filas = [
            ("Archivo", capa.nombre),
            ("Polígonos", str(capa.num_poligonos)),
            ("Construcciones", construcciones),
        ]
        for campo, origen in capa.dominios_externos.items():
            filas.append((f"Dominio de «{campo}»", origen))
        if capa.num_informales:
            nombres = capa.nombres_predios_informales
            lista = ", ".join(nombres[: self.PREDIOS_VISIBLES])
            if len(nombres) > self.PREDIOS_VISIBLES:
                lista += f" y {len(nombres) - self.PREDIOS_VISIBLES} más"
            predios = f"predio{'s' if len(nombres) > 1 else ''} {lista}"
            poligonos = "polígono" if capa.num_informales == 1 else "polígonos"
            filas.append(("Informalidades", f"{capa.num_informales} {poligonos} ({predios})"))
        unidades, comunes = capa.contar_unidades(capa.campo_npn)
        if unidades:
            texto = "1 unidad predial" if unidades == 1 else f"{unidades} unidades prediales"
            if comunes:
                texto += f" y {comunes} de zonas comunes"
            filas.append(("Propiedad horizontal", texto))
        return [
            *filas,
            ("Sistema de coordenadas", crs.to_string() if crs is not None else "Sin definir"),
            (f"Columnas ({len(campos)})", columnas or "—"),
        ]


@dataclass(frozen=True)
class GrupoLote:
    """Una imagen del lote: su nombre de archivo (sin extensión) y sus polígonos."""

    nombre: str
    indices: tuple  # índices de la capa de unidades


@dataclass(frozen=True)
class ResultadoLote:
    """Resumen de un lote de croquis."""

    carpeta: Path
    imagenes: int
    con_informalidades: int  # imágenes con al menos un croquis de informalidad
    omitidos: int  # grupos sin nada que dibujar
    unidades_sueltas: int  # polígonos que no caen en ningún grupo
    motivo_sueltas: str = "fuera de toda construcción"
    errores: tuple[str, ...] = ()
    cancelado: bool = False
    resumen: Path | None = None


@dataclass(frozen=True)
class Descarga:
    """Archivo descargable de un release (ejecutable de una plataforma)."""

    nombre: str
    url: str
    tamano: int


@dataclass(frozen=True)
class InfoRelease:
    """Release publicado en GitHub."""

    version: Version
    url_pagina: str
    notas: str = ""
    descarga: Descarga | None = None


@dataclass(frozen=True)
class ResultadoActualizacion:
    """Resultado de comparar la versión instalada con el último release."""

    actual: Version
    ultimo: InfoRelease

    @property
    def hay_nueva(self) -> bool:
        return self.ultimo.version > self.actual
