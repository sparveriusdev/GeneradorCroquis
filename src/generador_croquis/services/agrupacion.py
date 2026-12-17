# ==============================================================================
# Archivo  : src/generador_croquis/services/agrupacion.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.6.0 | 2026-12-17 | agrupar_unidades(): un croquis por unidad predial
#          |            | (propiedad horizontal o condominio), con el resto de
#          |            | su piso o las unidades vecinas en gris. Las zonas
#          |            | comunes solo salen como referencia. Si el campo indica
#          |            | el piso de la unidad, 90 a 99 son sótanos.
#   v1.5.0 | 2026-12-04 | Referencia de una informalidad: formales a menos de
#          |            | DISTANCIA_REFERENCIA_INFORMAL o, si no hay, la más
#          |            | cercana.
#   v1.4.0 | 2026-11-20 | Informalidades (NPN con 2 en la posición 22): nunca
#          |            | se mezclan con las construcciones formales aunque
#          |            | compartan identificador. Con incluir_informales se
#          |            | agrupan aparte (por predio e identificador), al
#          |            | final y con la construcción formal cercana como
#          |            | referencia; si no, se omiten.
#   v1.3.0 | 2026-11-06 | Uso de cada parte (campo_uso), traducido con el
#          |            | dominio de la capa y en el mismo orden que las partes.
#   v1.2.0 | 2026-11-05 | Transmite el significado del campo de pisos.
#   v1.1.0 | 2026-11-05 | Guarda el piso de cada parte y ordena las partes
#          |            | de abajo hacia arriba (colores fijos por piso).
#   v1.0.0 | 2026-11-05 | Creación. Regla de negocio "polígonos con el mismo
#          |            | identificador forman una construcción", extraída de
#          |            | generar_croquis(). Mejora: los pisos se leen con
#          |            | conversión numérica tolerante (valores no numéricos
#          |            | se ignoran en vez de anular todo el grupo).
# ==============================================================================
"""Agrupación de polígonos en construcciones."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable

import geopandas as gpd
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

from generador_croquis.config import DISTANCIA_REFERENCIA_INFORMAL
from generador_croquis.domain.models import (
    CapaCargada,
    Construccion,
    SeleccionCampos,
    SignificadoPisos,
)
from generador_croquis.domain.npn import UnidadPredial, nivel_piso
from generador_croquis.services.geometria import poligonos_de


def _piso(valor: object, ubicacion: bool) -> int | None:
    """Piso del polígono; si es su ubicación (no un total), 90 a 99 son sótanos (< 0)."""
    numero = pd.to_numeric(pd.Series([valor]), errors="coerce").iloc[0]
    if pd.isna(numero):
        return None
    return nivel_piso(int(numero)) if ubicacion else int(numero)


def _construccion(
    capa: CapaCargada,
    seleccion: SeleccionCampos,
    clave: str,
    grupo: gpd.GeoDataFrame,
    predio_informal: str | None = None,
    referencia: tuple[Polygon | MultiPolygon, ...] = (),
    unidad: UnidadPredial | None = None,
) -> Construccion:
    campo_pisos = seleccion.campo_pisos if seleccion.campo_pisos in grupo.columns else None
    campo_uso = seleccion.campo_uso if seleccion.campo_uso in grupo.columns else None
    partes = list(grupo.geometry)
    usos: list[str | None] = (
        [capa.texto_valor(campo_uso, v) for v in grupo[campo_uso]] if campo_uso else []
    )
    ubicacion = seleccion.significado_pisos is SignificadoPisos.UBICACION
    pisos_partes: list[int | None] = []
    if campo_pisos:
        pisos_partes = [_piso(v, ubicacion) for v in grupo[campo_pisos]]
        # De abajo hacia arriba (sin piso al final); estable para partes del mismo piso.
        orden = sorted(
            range(len(partes)), key=lambda i: (pisos_partes[i] is None, pisos_partes[i] or 0)
        )
        partes = [partes[i] for i in orden]
        pisos_partes = [pisos_partes[i] for i in orden]
        usos = [usos[i] for i in orden] if usos else []
    return Construccion(
        identificador=clave,
        partes=tuple(partes),
        pisos=max((p for p in pisos_partes if p is not None), default=None),
        pisos_partes=tuple(pisos_partes),
        significado_pisos=seleccion.significado_pisos,
        usos_partes=tuple(usos),
        predio_informal=predio_informal,
        referencia=referencia,
        unidad=unidad,
    )


def _referencia(formales: gpd.GeoDataFrame, zona) -> tuple[Polygon | MultiPolygon, ...]:
    """Silueta de las formales cercanas a una informalidad; si no hay, la más cercana."""
    if formales.empty:
        return ()
    distancias = formales.geometry.distance(zona)
    cercanas = formales.geometry[distancias <= DISTANCIA_REFERENCIA_INFORMAL]
    if cercanas.empty:
        cercanas = formales.geometry[distancias == distancias.min()]
    return tuple(poligonos_de(unary_union(list(cercanas))))


def _orden(clave: str, sin_campo: bool) -> tuple:
    return (int(clave),) if sin_campo else (clave,)


def agrupar_unidades(
    capa: CapaCargada, seleccion: SeleccionCampos, indices: Iterable | None = None
) -> list[Construccion]:
    """Un croquis por unidad predial; sus partes (dúplex, garaje…) van juntas.

    En gris, sin cotas: en propiedad horizontal, el resto de su piso en la misma torre; en un
    condominio, las unidades vecinas (todas las casas harían diminuta la unidad). Con
    ``indices`` solo se dibujan esas unidades, pero la referencia sale de toda la capa.
    """
    gdf = capa.gdf
    unidades = capa.unidades(seleccion.unidad_activa).dropna()
    if unidades.empty:
        return []
    campo_pisos = (
        seleccion.campo_pisos
        if seleccion.significado_pisos is SignificadoPisos.UBICACION
        and seleccion.campo_pisos in gdf.columns
        else None
    )
    niveles = (
        gdf.loc[unidades.index, campo_pisos].map(lambda v: _piso(v, True)).astype(float)
        if campo_pisos
        else None
    )
    tabla = pd.DataFrame(
        {
            "codigo": [u.codigo for u in unidades],
            "comun": [u.es_comun for u in unidades],
            "predio": [u.predio for u in unidades],
            "torre": [u.torre or "" for u in unidades],
            "piso": [float(u.piso) if u.piso else float("nan") for u in unidades],
        },
        index=unidades.index,
    )
    if niveles is not None:
        tabla["piso"] = niveles.fillna(tabla["piso"])

    dibujar = tabla[~tabla["comun"]]
    if indices is not None:
        dibujar = dibujar[dibujar.index.isin(list(indices))]
    resultado = []
    for codigo, propias in dibujar.groupby("codigo", sort=True):
        unidad = unidades[propias.index[0]]
        otras = tabla[(tabla["predio"] == unidad.predio) & (tabla["codigo"] != codigo)]
        grupo = gdf.loc[propias.index]
        if unidad.condominio:
            zona = unary_union(list(grupo.geometry))
            referencia = _referencia(gdf.loc[otras.index], zona)
        else:
            # Una zona común sin torre o sin piso en el código sirve a todas las unidades.
            misma_torre = otras["torre"].eq(unidad.torre or "") | (
                otras["comun"] & otras["torre"].eq("")
            )
            mismo_piso = otras["piso"].isin(propias["piso"].dropna()) | (
                otras["piso"].isna() & (otras["comun"] | propias["piso"].isna().all())
            )
            vecinas = gdf.geometry[otras.index[misma_torre & mismo_piso]]
            # Cada polígono con su contorno: se distinguen los apartamentos vecinos.
            referencia = tuple(p for g in vecinas for p in poligonos_de(g))
        resultado.append(
            _construccion(
                capa, seleccion, unidad.numero, grupo, referencia=referencia, unidad=unidad
            )
        )
    return resultado


def agrupar_construcciones(capa: CapaCargada, seleccion: SeleccionCampos) -> list[Construccion]:
    """Convierte la capa en una lista de construcciones ordenadas por identificador.

    Las informalidades van aparte, después de las formales, y solo si se piden. Con un croquis
    por unidad predial, las unidades van al principio y sus polígonos no se dibujan de nuevo.
    """
    unidades = agrupar_unidades(capa, seleccion)
    if unidades:
        resto = dataclasses.replace(
            capa, gdf=capa.gdf[capa.unidades(seleccion.unidad_activa).isna()]
        )
        sin_unidades = dataclasses.replace(seleccion, por_unidad=False)
        return unidades + (agrupar_construcciones(resto, sin_unidades) if len(resto.gdf) else [])
    gdf = capa.gdf
    sin_campo = not (seleccion.campo_id and seleccion.campo_id in gdf.columns)
    claves = capa.claves(seleccion.campo_id)
    predios = capa.predios_informales
    formal = predios.isna()

    formales = gdf[formal]
    construcciones = [
        _construccion(capa, seleccion, str(clave), grupo)
        for clave, grupo in formales.groupby(claves[formal], sort=True)
    ]
    construcciones.sort(key=lambda c: _orden(c.identificador, sin_campo))

    if seleccion.incluir_informales and not formal.all():
        informales = gdf[~formal]
        adicionales = [
            _construccion(
                capa,
                seleccion,
                str(clave),
                grupo,
                predio_informal=str(predio),
                referencia=_referencia(formales, unary_union(list(grupo.geometry))),
            )
            for (predio, clave), grupo in informales.groupby(
                [predios[~formal], claves[~formal]], sort=True
            )
        ]
        adicionales.sort(key=lambda c: (c.predio_informal, *_orden(c.identificador, sin_campo)))
        construcciones.extend(adicionales)
    return construcciones
