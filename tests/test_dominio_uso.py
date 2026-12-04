# ==============================================================================
# Archivo  : tests/test_dominio_uso.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.0.0 | 2026-12-04 | Creación. Capas exportadas sin dominios: lectura
#          |            | del CSV, detección de códigos sin dominio, dominio
#          |            | de usos incluido y oferta del controlador.
# ==============================================================================
from __future__ import annotations

import geopandas as gpd
import pytest
from shapely.geometry import box

from generador_croquis.config import ARCHIVO_DOMINIO_USO, Configuracion
from generador_croquis.controller import ControladorCroquis
from generador_croquis.controller.controlador import OPCION_DOMINIO_CSV, OPCION_SIN_DOMINIO
from generador_croquis.data import LectorCapas, leer_dominio_csv
from generador_croquis.domain import ArchivoInvalidoError, CapaCargada
from generador_croquis.domain.models import ResumenCapa
from generador_croquis.rendering import RenderizadorMatplotlib
from generador_croquis.services import (
    ServicioCroquis,
    aplicar_dominio,
    codigos_sin_dominio,
    reconocidos,
)

VIVIENDA = "(Residencial) Vivienda hasta 3 pisos"


@pytest.mark.parametrize(
    ("contenido", "esperado"),
    [
        ("Code,Description\n11,Vivienda\n93,Anexo\n", {"11": "Vivienda", "93": "Anexo"}),
        (
            "codigo;descripcion\n11.0;Vivienda; con punto y coma\n",
            {"11": "Vivienda; con punto y coma"},
        ),
        ('11,"Casa, lote"\n\n12,Otra\n', {"11": "Casa, lote", "12": "Otra"}),
    ],
)
def test_leer_dominio_csv(tmp_path, contenido, esperado):
    ruta = tmp_path / "d.csv"
    ruta.write_text(contenido, encoding="utf-8")
    assert leer_dominio_csv(ruta) == esperado


def test_csv_sin_pares_es_invalido(tmp_path):
    ruta = tmp_path / "d.csv"
    ruta.write_text("solo una columna\n", encoding="utf-8")
    with pytest.raises(ArchivoInvalidoError, match="dos columnas"):
        leer_dominio_csv(ruta)


def test_dominio_de_usos_incluido():
    dominio = leer_dominio_csv(ARCHIVO_DOMINIO_USO)
    assert len(dominio) > 100
    assert dominio["11"] == VIVIENDA


def gdf(usos) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"codigo": ["A", "A", "B"], "piso": [1, 2, 1], "USO": usos},
        geometry=[box(0, 0, 10, 5), box(0, 0, 4, 4), box(20, 0, 26, 4)],
        crs="EPSG:9377",
    )


def test_codigos_sin_dominio():
    capa = CapaCargada(gdf=gdf([11.0, 93.0, None]), nombre="x")
    assert codigos_sin_dominio(capa, "USO") == ["11", "93"]
    assert codigos_sin_dominio(capa, "codigo") == []  # texto: no necesita dominio
    assert codigos_sin_dominio(capa, None) == []
    con_dominio = CapaCargada(gdf=capa.gdf, nombre="x", dominios={"USO": {"11": "V"}})
    assert codigos_sin_dominio(con_dominio, "USO") == []


def test_aplicar_dominio_y_resumen():
    capa = CapaCargada(gdf=gdf([11.0, 999.0, None]), nombre="x")
    dominio = leer_dominio_csv(ARCHIVO_DOMINIO_USO)
    assert reconocidos(["11", "999"], dominio) == 1
    nueva = aplicar_dominio(capa, "USO", dominio, "usos.csv")
    assert nueva.texto_valor("USO", 11.0) == VIVIENDA
    assert nueva.texto_valor("USO", 999) == "999"  # sin descripción: el código
    filas = dict(ResumenCapa(nueva, "codigo", None).filas())
    assert filas["Dominio de «USO»"] == "usos.csv (1 de 2 códigos)"
    assert capa.dominios == {}  # la original no cambia


class Vista:
    def __init__(self, eleccion, csv=None):
        self.eleccion, self.csv = eleccion, csv
        self.preguntas, self.errores, self.figuras = [], [], []

    def seleccionar_opcion(self, titulo, mensaje, opciones):
        self.preguntas.append(opciones)
        return self.eleccion(opciones)

    def pedir_archivo_csv(self):
        return self.csv

    def mostrar_error(self, titulo, mensaje):
        self.errores.append(mensaje)

    def mostrar_resumen(self, filas, avisos):
        self.resumen = dict(filas)

    def mostrar_figura(self, figura):
        self.figuras.append(figura)

    def __getattr__(self, nombre):
        return lambda *args, **kwargs: None


def abrir(tmp_path, vista, usos=(11.0, 93.0, None)):
    ruta = tmp_path / "usos.shp"
    gdf(list(usos)).to_file(ruta, engine="pyogrio")
    servicio = ServicioCroquis(LectorCapas(), RenderizadorMatplotlib(), Configuracion())
    ctrl = ControladorCroquis(vista, servicio)
    ctrl.cargar_archivo(ruta)
    return ctrl


def test_al_abrir_ofrece_el_dominio_incluido(tmp_path):
    vista = Vista(lambda opciones: opciones[0])
    ctrl = abrir(tmp_path, vista)
    (opciones,) = vista.preguntas
    assert opciones[0].endswith("(reconoce 2 de 2 códigos)")
    assert opciones[1:] == [OPCION_DOMINIO_CSV, OPCION_SIN_DOMINIO]
    assert ctrl.estado.capa.texto_valor("USO", 11) == VIVIENDA
    assert vista.resumen["Dominio de «USO»"] == "usos LADM-COL incluido (2 de 2 códigos)"
    ctrl.cambiar_campo_uso("USO")  # ya se preguntó: no vuelve a preguntar
    assert len(vista.preguntas) == 1


def test_no_aplicar_deja_los_codigos(tmp_path):
    vista = Vista(lambda opciones: OPCION_SIN_DOMINIO)
    ctrl = abrir(tmp_path, vista)
    assert ctrl.estado.capa.texto_valor("USO", 11) == "11"
    assert "Dominio de «USO»" not in vista.resumen


def test_resumen_abrevia_muchos_predios_informales():
    npn = [f"99001010000110005P{n:03d}200000000" for n in range(1, 9)]
    capa = CapaCargada(
        gdf=gpd.GeoDataFrame(
            {"NPN": npn}, geometry=[box(i, 0, i + 1, 1) for i in range(8)], crs="EPSG:9377"
        ),
        nombre="x",
        campo_npn="NPN",
    )
    filas = dict(ResumenCapa(capa, None, None).filas())
    assert filas["Informalidades"] == ("8 polígonos (predios P001, P002, P003, P004, P005 y 3 más)")


def test_dominio_desde_csv_del_usuario(tmp_path):
    csv = tmp_path / "mis_usos.csv"
    csv.write_text("11;Casa\n93;Kiosco\n", encoding="utf-8")
    vista = Vista(lambda opciones: OPCION_DOMINIO_CSV, str(csv))
    ctrl = abrir(tmp_path, vista)
    assert ctrl.estado.capa.texto_valor("USO", 93.0) == "Kiosco"
    assert vista.resumen["Dominio de «USO»"] == "mis_usos.csv (2 de 2 códigos)"


def test_csv_que_no_reconoce_ningun_codigo(tmp_path):
    csv = tmp_path / "otro.csv"
    csv.write_text("1,Uno\n2,Dos\n", encoding="utf-8")
    vista = Vista(lambda opciones: OPCION_DOMINIO_CSV, str(csv))
    ctrl = abrir(tmp_path, vista)
    assert "no tiene ninguno de los códigos" in vista.errores[0]
    assert ctrl.estado.capa is not None  # la capa sigue abierta, sin dominio
    assert ctrl.estado.capa.texto_valor("USO", 11) == "11"


def test_un_solo_codigo_en_singular(tmp_path):
    vista = Vista(lambda opciones: opciones[0])
    abrir(tmp_path, vista, usos=(11.0, 11.0, None))
    assert vista.preguntas[0][0].endswith("(reconoce 1 de 1 código)")
    assert vista.resumen["Dominio de «USO»"] == "usos LADM-COL incluido (1 de 1 código)"


def test_codigos_fuera_del_catalogo_solo_ofrecen_csv(tmp_path):
    vista = Vista(lambda opciones: OPCION_SIN_DOMINIO)
    abrir(tmp_path, vista, usos=(5000.0, 5001.0, None))
    assert vista.preguntas == [[OPCION_DOMINIO_CSV, OPCION_SIN_DOMINIO]]


def test_uso_en_texto_no_pregunta(tmp_path):
    vista = Vista(lambda opciones: opciones[0])
    abrir(tmp_path, vista, usos=("Residencial", "Comercio", None))
    assert vista.preguntas == []
