# ==============================================================================
# Archivo  : tests/test_lote.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.0.0 | 2026-12-04 | Creación. Lote de croquis (pestaña «Masivo»):
#          |            | nombres de archivo, asignación de unidades a
#          |            | construcciones, plan por capa y por campo, capa de
#          |            | agrupación de la misma GDB, imágenes y resumen CSV,
#          |            | informalidades, cancelación y controlador. Datos
#          |            | sintéticos.
# ==============================================================================
from __future__ import annotations

import csv
import math
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box

from generador_croquis.config import ARCHIVO_RESUMEN_LOTE, Configuracion
from generador_croquis.controller import ControladorCroquis, ControladorMasivo
from generador_croquis.controller.masivo import POR_CAMPO, POR_CAPA
from generador_croquis.data import LectorCapas
from generador_croquis.domain import (
    CapaCargada,
    OpcionesAcotado,
    OrigenCapa,
    PasoSeleccion,
    SeleccionCampos,
    SignificadoPisos,
)
from generador_croquis.rendering import RenderizadorMatplotlib
from generador_croquis.services import ServicioCroquis, ServicioLote
from generador_croquis.services.lote import (
    SIN_NOMBRE,
    asignar_a_grupos,
    nombre_archivo,
    plan_por_campo,
    plan_por_capa,
    texto_nombre,
)

FORMAL = "990010100001100050092000000000"
INFORMAL = "99001010000110005P001200000000"


@pytest.mark.parametrize(
    ("valor", "texto"),
    [(1.0, "1"), (2.5, "2.5"), ("A B/C", "A_B_C"), (None, ""), (math.nan, ""), (" 7 ", "7")],
)
def test_texto_nombre(valor, texto):
    assert texto_nombre(valor) == texto


def test_nombre_archivo_une_con_guion_bajo():
    assert nombre_archivo([FORMAL, "1"]) == f"{FORMAL}_1"
    assert nombre_archivo([FORMAL, None]) == FORMAL
    assert nombre_archivo([None]) == SIN_NOMBRE


def unidades() -> gpd.GeoDataFrame:
    """Construcción A (dos pisos y un anexo), informalidad dentro de B y un polígono suelto."""
    return gpd.GeoDataFrame(
        {
            "IDENTIFICADOR": ["1", "1", "2", "1", "9"],
            "PLANTA_UBICACION": [1, 2, 1, 1, 1],
            "CODIGO_UNIDAD_CONSTRUCCION": [FORMAL, FORMAL, FORMAL, INFORMAL, FORMAL],
        },
        geometry=[
            box(0, 0, 10, 8),
            box(0, 0, 10, 8),
            box(12, 0, 15, 3),
            box(20, 0, 26, 7),
            box(100, 100, 105, 105),
        ],
        crs="EPSG:9377",
    )


def construcciones() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "CODIGO_CONSTRUCCION": [INFORMAL, FORMAL, FORMAL],
            "ETIQUETA": ["1", "1", "1"],  # A y A' repiten nombre
        },
        geometry=[box(19, -1, 27, 8), box(-1, -1, 16, 9), box(40, 40, 45, 45)],
        crs="EPSG:9377",
    )


def capa(**kwargs) -> CapaCargada:
    return CapaCargada(
        gdf=unidades(), nombre="unidades", campo_npn="CODIGO_UNIDAD_CONSTRUCCION", **kwargs
    )


def seleccion(incluir: bool = True) -> SeleccionCampos:
    return SeleccionCampos(
        "IDENTIFICADOR", "PLANTA_UBICACION", SignificadoPisos.UBICACION, None, incluir
    )


def test_asignar_por_punto_interior_o_superposicion():
    grupos = construcciones()
    grupos.loc[1, "geometry"] = box(-1, -1, 9, 9)  # el anexo ya no queda dentro
    grupos.loc[2, "geometry"] = box(14, 0, 16, 3)  # pero se superpone con este
    asignacion = asignar_a_grupos(unidades(), grupos)
    assert asignacion.tolist()[:4] == [1, 1, 2, 0]
    assert asignacion.isna().tolist() == [False, False, False, False, True]


def test_plan_por_capa_numera_los_repetidos_y_separa_las_sueltas():
    plan, sueltas = plan_por_capa(capa(), construcciones(), ["CODIGO_CONSTRUCCION", "ETIQUETA"])
    assert [(g.nombre, g.indices) for g in plan] == [
        (f"{FORMAL}_1", (0, 1, 2)),
        (f"{FORMAL}_1_2", ()),
        (f"{INFORMAL}_1", (3,)),
    ]
    assert sueltas == [4]


def test_plan_por_campo():
    plan, sueltas = plan_por_campo(capa(), "CODIGO_UNIDAD_CONSTRUCCION")
    assert [(g.nombre, len(g.indices)) for g in plan] == [(FORMAL, 4), (INFORMAL, 1)]
    assert sueltas == []


def servicio() -> ServicioLote:
    return ServicioLote(LectorCapas(), RenderizadorMatplotlib())


@pytest.mark.parametrize(("incluir", "imagenes"), [(True, 2), (False, 1)])
def test_generar_imagenes_y_resumen(tmp_path, incluir, imagenes):
    plan, sueltas = plan_por_capa(capa(), construcciones(), ["CODIGO_CONSTRUCCION", "ETIQUETA"])
    progreso = []
    resultado = servicio().generar(
        capa(),
        plan,
        sueltas,
        seleccion(incluir),
        OpcionesAcotado(),
        tmp_path / "salida",
        "JPG",
        progreso.append,
    )
    archivos = sorted(p.name for p in (tmp_path / "salida").glob("*.jpg"))
    esperados = [f"{FORMAL}_1.jpg", f"{INFORMAL}_1.jpg"][:imagenes]
    assert archivos == esperados
    assert (resultado.imagenes, resultado.con_informalidades) == (imagenes, int(incluir))
    assert resultado.omitidos == 3 - imagenes and resultado.unidades_sueltas == 1
    assert progreso[-1] == 1.0
    with (tmp_path / "salida" / ARCHIVO_RESUMEN_LOTE).open(encoding="utf-8-sig") as f:
        filas = list(csv.DictReader(f, delimiter=";"))
    assert filas[0] == {
        "archivo": f"{FORMAL}_1.jpg",
        "tipo": "formal",
        "croquis": "2",
        "poligonos": "3",
        "nota": "",
    }
    assert filas[-1]["tipo"] == "suelta"


def test_croquis_informal_lleva_la_formal_de_toda_la_capa(tmp_path):
    lote = servicio()
    plan, _ = plan_por_capa(capa(), construcciones(), ["CODIGO_CONSTRUCCION"])
    (informal,) = [g for g in plan if g.nombre == INFORMAL]
    (c,) = lote.construcciones(capa(), informal, seleccion())
    assert c.predio_informal == "P001"
    assert sum(p.area for p in c.referencia) == pytest.approx(9)  # el anexo, a 5 m


def test_cancelar_detiene_el_lote(tmp_path):
    plan, sueltas = plan_por_capa(capa(), construcciones(), ["CODIGO_CONSTRUCCION"])
    resultado = servicio().generar(
        capa(),
        plan,
        sueltas,
        seleccion(),
        OpcionesAcotado(),
        tmp_path,
        "PNG",
        cancelado=lambda: True,
    )
    assert resultado.cancelado and resultado.imagenes == 0


@pytest.fixture
def gdb_catastro(tmp_path):
    ruta = tmp_path / "catastro.gdb"
    try:
        unidades().to_file(ruta, layer="u_unidadconstruccion", driver="OpenFileGDB")
        construcciones().to_file(ruta, layer="u_construccion", driver="OpenFileGDB")
        construcciones().to_file(ruta, layer="u_terreno", driver="OpenFileGDB")
    except Exception as exc:  # GDAL < 3.6 no escribe OpenFileGDB
        pytest.skip(f"El GDAL instalado no permite escribir GDB: {exc}")
    return ruta


def test_capa_de_agrupacion_de_la_misma_gdb(gdb_catastro):
    croquis = ServicioCroquis(LectorCapas(), RenderizadorMatplotlib())
    unidades_gdb = croquis.cargar(gdb_catastro, lambda t, m, o: "u_unidadconstruccion").capa
    lote = servicio()
    assert lote.capas_agrupacion(unidades_gdb) == ["u_construccion", "u_terreno"]
    grupos = lote.leer_agrupacion(unidades_gdb, "u_construccion")
    assert len(grupos) == 3 and "ETIQUETA" in grupos.columns


def test_sin_origen_no_hay_capas_de_agrupacion():
    assert ServicioLote.capas_agrupacion(capa()) == []
    origen = OrigenCapa(Path("x.gdb"), (PasoSeleccion("Seleccionar capa", ("a", "b"), "a"),))
    assert ServicioLote.capas_agrupacion(capa(origen=origen)) == ["b"]


# ── controlador ─────────────────────────────────────────────────────────────


class EjecutorSincrono:
    def ejecutar(self, tarea, al_terminar, al_fallar, al_progresar=None):
        try:
            resultado = tarea(al_progresar or (lambda _f: None))
        except Exception as exc:
            al_fallar(exc)
        else:
            al_terminar(resultado)


class VistaFalsa:
    """Sirve para las dos pestañas: guarda lo que le muestran y acepta todo."""

    def __init__(self):
        self.eventos: dict[str, tuple] = {}
        self.avisos: list[str] = []

    def seleccionar_opcion(self, titulo, mensaje, opciones):
        return "u_unidadconstruccion"

    def confirmar(self, titulo, mensaje):
        return True

    def mostrar_aviso(self, titulo, mensaje):
        self.avisos.append(mensaje)

    mostrar_error = mostrar_aviso

    def __getattr__(self, nombre):
        return lambda *args: self.eventos.__setitem__(nombre, args)


def test_controlador_masivo_de_punta_a_punta(gdb_catastro, tmp_path):
    vista, vista_lote = VistaFalsa(), VistaFalsa()
    ctrl = ControladorCroquis(
        vista, ServicioCroquis(LectorCapas(), RenderizadorMatplotlib(), Configuracion())
    )
    parametros = ("IDENTIFICADOR", "PLANTA_UBICACION", True, "0.15", "ubicacion", None, True)
    masivo = ControladorMasivo(
        vista_lote, servicio(), EjecutorSincrono(), lambda: ctrl.configuracion(*parametros)
    )
    ctrl.suscribir(masivo.capa_cargada)

    masivo.generar(POR_CAPA, "u_construccion", None, None, str(tmp_path), "JPG")
    assert "Primero abra" in vista_lote.avisos[-1]

    ctrl.cargar_archivo(gdb_catastro)
    capas, sugerida, _campos, campo = vista_lote.eventos["configurar_agrupacion"]
    assert (capas, sugerida, campo) == (
        ["u_construccion", "u_terreno"],
        "u_construccion",
        "CODIGO_UNIDAD_CONSTRUCCION",
    )
    _campos, campo1, campo2 = vista_lote.eventos["configurar_nombre"]
    assert (campo1, campo2) == ("CODIGO_CONSTRUCCION", "ETIQUETA")
    assert vista_lote.eventos["mostrar_ejemplo"] == (f"{INFORMAL}_1",)

    masivo.generar(POR_CAPA, "u_construccion", campo1, campo2, None, "JPG")
    assert "carpeta" in vista_lote.avisos[-1]
    masivo.generar(POR_CAPA, "u_construccion", campo1, campo2, str(tmp_path / "s"), "JPG")
    assert masivo.ultimo.imagenes == 2 and masivo.ultimo.unidades_sueltas == 1
    assert vista_lote.eventos["mostrar_estado"][0].startswith("Lote terminado: 2 imágenes")

    masivo.generar(POR_CAMPO, "CODIGO_UNIDAD_CONSTRUCCION", None, None, str(tmp_path / "c"), "PNG")
    assert sorted(p.name for p in (tmp_path / "c").glob("*.png")) == [
        f"{FORMAL}.png",
        f"{INFORMAL}.png",
    ]


def test_sin_capas_en_el_archivo_se_agrupa_por_campo(shapefile):
    vista, vista_lote = VistaFalsa(), VistaFalsa()
    ctrl = ControladorCroquis(vista, ServicioCroquis(LectorCapas(), RenderizadorMatplotlib()))
    masivo = ControladorMasivo(vista_lote, servicio(), EjecutorSincrono(), lambda: None)
    ctrl.suscribir(masivo.capa_cargada)
    ctrl.cargar_archivo(shapefile)
    capas, sugerida, _campos, _campo = vista_lote.eventos["configurar_agrupacion"]
    assert (capas, sugerida) == ([], None)
    assert vista_lote.eventos["mostrar_capa"][1] is True
