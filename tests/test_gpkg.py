# ==============================================================================
# Archivo  : tests/test_gpkg.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.0.1 | 2026-12-17 | Conexiones sqlite cerradas con closing() (Windows
#          |            | no deja borrar archivos abiertos).
#   v1.0.0 | 2026-12-17 | Creación. GeoPackage: capas con geometría, tabla de
#          |            | atributos ignorada, dominios (enum), dentro de un
#          |            | .zip, CRS geográfico y capa de agrupación del lote.
#          |            | Datos sintéticos.
# ==============================================================================
from __future__ import annotations

import sqlite3
import zipfile
from contextlib import closing

import geopandas as gpd
import pytest
from shapely.geometry import box

from generador_croquis.data import FuenteGpkg, LectorCapas
from generador_croquis.data.dominios import leer_dominios_gpkg
from generador_croquis.domain.exceptions import ArchivoInvalidoError
from generador_croquis.rendering import RenderizadorMatplotlib
from generador_croquis.services import ServicioCroquis, ServicioLote


def unidades(crs: str = "EPSG:9377") -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"IDENTIFICADOR": ["1", "1", "2"], "PLANTA_UBICACION": [1, 2, 1], "USO": [11, 11, 93]},
        geometry=[box(0, 0, 10, 8), box(0, 0, 10, 8), box(20, 0, 25, 5)],
        crs=crs,
    )


def agregar_dominio(ruta, capa: str, campo: str, codigos: dict[str, str]) -> None:
    """Dominio codificado como lo escriben GDAL y QGIS (extensión de esquema)."""
    with closing(sqlite3.connect(ruta)) as con, con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS gpkg_data_columns (
                table_name TEXT, column_name TEXT, name TEXT, title TEXT,
                description TEXT, mime_type TEXT, constraint_name TEXT);
            CREATE TABLE IF NOT EXISTS gpkg_data_column_constraints (
                constraint_name TEXT, constraint_type TEXT, value TEXT, min NUMERIC,
                min_is_inclusive BOOLEAN, max NUMERIC, max_is_inclusive BOOLEAN,
                description TEXT);
            """
        )
        con.execute(
            "INSERT INTO gpkg_data_columns (table_name, column_name, constraint_name) "
            "VALUES (?, ?, 'dominio_uso')",
            (capa, campo),
        )
        con.executemany(
            "INSERT INTO gpkg_data_column_constraints (constraint_name, constraint_type, "
            "value, description) VALUES ('dominio_uso', 'enum', ?, ?)",
            list(codigos.items()),
        )


@pytest.fixture
def gpkg(tmp_path):
    ruta = tmp_path / "catastro.gpkg"
    unidades().to_file(ruta, layer="u_unidadconstruccion", driver="GPKG")
    gpd.GeoDataFrame(
        {"CODIGO_CONSTRUCCION": ["A"], "ETIQUETA": ["1"]},
        geometry=[box(-1, -1, 30, 10)],
        crs="EPSG:9377",
    ).to_file(ruta, layer="u_construccion", driver="GPKG")
    # Tabla sin geometría (p. ej. un dominio de LADM-COL): no se ofrece como capa.
    with closing(sqlite3.connect(ruta)) as con, con:
        con.execute("CREATE TABLE lc_usotipo (t_id INTEGER, dispname TEXT)")
        con.execute(
            "INSERT INTO gpkg_contents (table_name, data_type, identifier) "
            "VALUES ('lc_usotipo', 'attributes', 'lc_usotipo')"
        )
    agregar_dominio(ruta, "u_unidadconstruccion", "USO", {"11": "(Residencial) Vivienda"})
    return ruta


def test_solo_capas_con_geometria(gpkg):
    assert FuenteGpkg.listar_capas(gpkg) == ["u_unidadconstruccion", "u_construccion"]


def test_leer_gpkg_pide_capa_y_lee_dominios(gpkg):
    preguntas = []

    def selector(titulo, mensaje, opciones):
        preguntas.append((titulo, opciones))
        return "u_unidadconstruccion"

    lectura = LectorCapas().leer(gpkg, selector)
    assert preguntas == [("Seleccionar capa", ["u_unidadconstruccion", "u_construccion"])]
    assert lectura.nombre == "catastro.gpkg > u_unidadconstruccion"
    assert len(lectura.gdf) == 3
    assert lectura.dominios == {"USO": {"11": "(Residencial) Vivienda"}}


def test_dominios_sin_tablas_de_esquema(tmp_path):
    ruta = tmp_path / "simple.gpkg"
    unidades().to_file(ruta, layer="unidades", driver="GPKG")
    assert leer_dominios_gpkg(ruta, "unidades") == {}


def test_una_sola_capa_no_pregunta(tmp_path):
    ruta = tmp_path / "simple.gpkg"
    unidades().to_file(ruta, layer="unidades", driver="GPKG")
    lectura = LectorCapas().leer(ruta, lambda *_: pytest.fail("no debía preguntar"))
    assert lectura.nombre == "simple.gpkg > unidades"


def test_gpkg_sin_capas_con_geometria(tmp_path):
    ruta = tmp_path / "tablas.gpkg"
    unidades().to_file(ruta, layer="unidades", driver="GPKG")
    with closing(sqlite3.connect(ruta)) as con, con:
        con.execute("DELETE FROM gpkg_geometry_columns")
        con.execute("UPDATE gpkg_contents SET data_type = 'attributes'")
    with pytest.raises(ArchivoInvalidoError, match="no tiene capas con geometría"):
        LectorCapas().leer(ruta, lambda *_: None)


def test_gpkg_invalido(tmp_path):
    ruta = tmp_path / "falso.gpkg"
    ruta.write_text("no soy un geopackage")
    with pytest.raises(ArchivoInvalidoError):
        LectorCapas().leer(ruta, lambda *_: None)


def test_gpkg_dentro_de_un_zip(gpkg, tmp_path):
    comprimido = tmp_path / "entrega.zip"
    with zipfile.ZipFile(comprimido, "w") as zf:
        zf.write(gpkg, "datos/catastro.gpkg")
    lectura = LectorCapas().leer(comprimido, lambda t, m, o: "u_unidadconstruccion")
    assert lectura.nombre == "entrega.zip > datos/catastro.gpkg > u_unidadconstruccion"
    assert lectura.dominios["USO"]["11"] == "(Residencial) Vivienda"


def test_gpkg_geografico_se_reproyecta(tmp_path):
    ruta = tmp_path / "wgs84.gpkg"
    unidades().to_crs("EPSG:4326").to_file(ruta, layer="unidades", driver="GPKG")
    servicio = ServicioCroquis(LectorCapas(), RenderizadorMatplotlib())
    capa = servicio.cargar(ruta, lambda *_: None).capa
    assert capa.gdf.crs.to_epsg() == 9377
    assert capa.avisos


def test_lote_usa_otra_capa_del_mismo_gpkg(gpkg):
    servicio = ServicioCroquis(LectorCapas(), RenderizadorMatplotlib())
    capa = servicio.cargar(gpkg, lambda t, m, o: "u_unidadconstruccion").capa
    assert capa.texto_valor("USO", 11) == "(Residencial) Vivienda"
    lote = ServicioLote(LectorCapas(), RenderizadorMatplotlib())
    assert lote.capas_agrupacion(capa) == ["u_construccion"]
    grupos = lote.leer_agrupacion(capa, "u_construccion")
    assert list(grupos["ETIQUETA"]) == ["1"]
