# ==============================================================================
# Archivo  : tests/test_unidad_predial.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.0.0 | 2026-12-17 | Creación. Propiedad horizontal y condominios: reglas
#          |            | del NPN, agrupación por unidad con el resto del piso
#          |            | en gris, campo elegido a mano, dibujo, controlador y
#          |            | lote. Datos sintéticos.
# ==============================================================================
from __future__ import annotations

import geopandas as gpd
import pytest
from shapely.geometry import box

from generador_croquis.controller import ControladorCroquis
from generador_croquis.controller.masivo import POR_UNIDAD, ControladorMasivo
from generador_croquis.data import LectorCapas
from generador_croquis.domain import OpcionesAcotado, SeleccionCampos, SignificadoPisos
from generador_croquis.domain.models import CapaCargada, GrupoLote, ResumenCapa
from generador_croquis.domain.npn import nivel_piso, unidad_por_numero, unidad_predial
from generador_croquis.rendering import RenderizadorMatplotlib
from generador_croquis.services import ServicioCroquis, ServicioLote, agrupar_construcciones
from generador_croquis.services.lote import plan_por_unidad

BASE = "99001010000110005P001"  # NPN ficticio hasta el terreno (21 posiciones)


def npn(condicion: str, torre: str, piso: str, unidad: str) -> str:
    return f"{BASE}{condicion}{torre}{piso}{unidad}"


A, B, C = npn("9", "01", "02", "0001"), npn("9", "01", "02", "0002"), npn("9", "01", "01", "0003")
COMUN = npn("9", "01", "02", "0000")
OTRA_TORRE = npn("9", "02", "02", "0004")
CASA1, CASA2 = npn("8", "01", "01", "0001"), npn("8", "02", "01", "0002")
FORMAL = npn("0", "00", "00", "0000")
INFORMAL = npn("2", "01", "00", "0001")  # termina en 0001 y no es una unidad predial


def capa(filas: list[tuple], **kwargs) -> CapaCargada:
    codigos, pisos, cajas = zip(*filas, strict=True)
    gdf = gpd.GeoDataFrame(
        {"IDENTIFICADOR": "1", "PLANTA": list(pisos), "CODIGO": list(codigos)},
        geometry=[box(*c) for c in cajas],
        crs="EPSG:9377",
    )
    return CapaCargada(gdf=gdf, nombre="unidades", **{"campo_npn": "CODIGO", **kwargs})


def edificio() -> CapaCargada:
    return capa(
        [
            (A, 2, (0, 0, 8, 6)),
            (A, 3, (0, 0, 8, 3)),  # dúplex: segunda parte de la misma unidad
            (B, 2, (10, 0, 18, 6)),
            (COMUN, 2, (8, 0, 10, 6)),
            (C, 1, (0, 0, 18, 6)),
            (OTRA_TORRE, 2, (30, 0, 38, 6)),
        ]
    )


def seleccion(**kwargs) -> SeleccionCampos:
    return SeleccionCampos(
        **{
            "campo_id": "IDENTIFICADOR",
            "campo_pisos": "PLANTA",
            "significado_pisos": SignificadoPisos.UBICACION,
            "campo_unidad": "CODIGO",
            "por_unidad": True,
            **kwargs,
        }
    )


def test_unidad_del_npn():
    unidad = unidad_predial(f" {A} ")
    assert (unidad.numero, unidad.torre, unidad.piso) == ("0001", "01", 2)
    assert unidad.terreno == "P001"
    assert not unidad.es_comun and not unidad.condominio
    assert unidad_predial(COMUN).es_comun
    assert unidad_predial(CASA1).condominio


@pytest.mark.parametrize("valor", [FORMAL, INFORMAL, A[:-1], None, 1])
def test_no_son_unidad_predial(valor):
    assert unidad_predial(valor) is None


def test_unidad_por_numero():
    assert unidad_por_numero("301", None).codigo == "301"
    assert unidad_por_numero("301", A).codigo == f"{A[:24]}_301"
    assert unidad_por_numero(None, A).es_comun
    assert unidad_por_numero("1", INFORMAL) is None


def test_un_croquis_por_unidad_con_el_resto_del_piso_en_gris():
    croquis = {c.unidad.codigo: c for c in agrupar_construcciones(edificio(), seleccion())}
    assert list(croquis) == [C, A, B, OTRA_TORRE]  # por NPN; las zonas comunes no salen solas
    assert croquis[A].num_partes == 2
    assert croquis[A].identificador == "0001"
    # En gris: la vecina y la zona común del piso; ni el piso 1 ni la otra torre.
    assert sorted(p.area for p in croquis[A].referencia) == [12, 48]
    assert croquis[A].texto_referencia == "Resto del piso"
    assert croquis[C].referencia == ()  # sola en su piso
    assert croquis[OTRA_TORRE].referencia == ()


def test_sin_campo_de_pisos_se_usa_el_piso_del_npn():
    croquis = agrupar_construcciones(edificio(), seleccion(campo_pisos=None))
    por_codigo = {c.unidad.codigo: c for c in croquis}
    assert len(por_codigo[B].referencia) == 3  # las dos partes de A y la zona común


def test_condominio_con_las_casas_vecinas_en_gris():
    c = capa([(CASA1, 1, (0, 0, 8, 6)), (CASA2, 1, (10, 0, 18, 6))])
    croquis = agrupar_construcciones(c, seleccion())
    assert [x.texto_referencia for x in croquis] == ["Unidades vecinas"] * 2
    assert croquis[0].referencia[0].bounds == (10, 0, 18, 6)


def test_lo_que_no_es_ph_se_dibuja_como_siempre():
    c = capa([(A, 1, (0, 0, 8, 6)), (FORMAL, 1, (20, 0, 28, 6)), (INFORMAL, 1, (30, 0, 35, 6))])
    croquis = agrupar_construcciones(c, seleccion(incluir_informales=True))
    assert [(x.es_unidad, x.es_informal) for x in croquis] == [
        (True, False),
        (False, False),
        (False, True),
    ]
    assert c.contar_construcciones("IDENTIFICADOR", True, "CODIGO") == 3
    assert len(agrupar_construcciones(c, seleccion(por_unidad=False))) == 1


def test_predio_matriz_sin_unidades_no_es_ph():
    c = capa([(npn("9", "01", "00", "0000"), 1, (0, 0, 8, 6))])
    assert c.contar_unidades("CODIGO") == (0, 0)
    assert len(agrupar_construcciones(c, seleccion())) == 1


def test_campo_con_solo_el_numero_de_la_unidad():
    c = capa([("x", 1, (0, 0, 8, 6)), ("y", 1, (8, 0, 16, 6))], campo_npn=None)
    c.gdf["APTO"] = [301.0, 302.0]
    croquis = agrupar_construcciones(c, seleccion(campo_unidad="APTO"))
    assert [x.identificador for x in croquis] == ["301", "302"]
    assert len(croquis[0].referencia) == 1


def test_pisos_90_a_99_son_sotanos():
    assert [nivel_piso(p) for p in (99, 98, 90, 89, 1)] == [-1, -2, -10, 89, 1]
    assert unidad_predial(npn("9", "01", "98", "0001")).piso == -2
    garaje = npn("9", "01", "99", "0001")
    c = capa([(garaje, 1, (0, 0, 8, 6)), (garaje, 99, (0, 0, 8, 6)), (A, 98, (0, 0, 5, 5))])
    croquis = {x.unidad.codigo: x for x in agrupar_construcciones(c, seleccion())}
    assert croquis[garaje].pisos_partes == (-1, 1)  # el sótano va debajo del piso 1
    assert croquis[garaje].descripcion_pisos == "Sótano 1, Piso 1"
    assert croquis[garaje].grupos_por_piso()[0].etiqueta == "Sótano 1 · 48.00 m²"
    assert croquis[A].descripcion_pisos == "Sótano 2"


def test_un_total_de_pisos_alto_no_es_un_sotano():
    c = capa([(FORMAL, 95, (0, 0, 8, 6))])
    (croquis,) = agrupar_construcciones(c, seleccion(significado_pisos=SignificadoPisos.TOTAL))
    assert croquis.descripcion_pisos == "95 pisos"


def test_sotano_sin_campo_de_pisos_en_el_titulo():
    c = capa([(npn("9", "01", "99", "0001"), 99, (0, 0, 8, 6))])
    croquis = agrupar_construcciones(c, seleccion(campo_pisos=None))
    figura = RenderizadorMatplotlib().renderizar(croquis, OpcionesAcotado())
    assert figura.axes[0].get_title().endswith("Torre 01  |  Sótano 1")


def test_resumen_de_la_capa():
    filas = dict(ResumenCapa(edificio(), "IDENTIFICADOR", "PLANTA").filas())
    assert filas["Propiedad horizontal"] == "4 unidades prediales y 1 de zonas comunes"


def test_titulo_y_leyenda():
    croquis = agrupar_construcciones(edificio(), seleccion())
    figura = RenderizadorMatplotlib().renderizar(croquis, OpcionesAcotado())
    eje = figura.axes[1]
    assert eje.get_title().startswith(
        "UNIDAD PREDIAL 0001\nPredio P001  |  Torre 01  |  Pisos 2, 3"
    )
    textos = [t.get_text() for t in eje.get_legend().get_texts()]
    assert textos[-1] == "Resto del piso\n(sin cotas)"


@pytest.fixture
def archivo(tmp_path):
    ruta = tmp_path / "ph.shp"
    edificio().gdf.to_file(ruta)
    return ruta


class VistaFalsa:
    """Acepta cualquier llamada y guarda los argumentos de la última de cada método."""

    def __init__(self):
        self.llamadas = {}

    def __getattr__(self, nombre):
        def registrar(*args):
            self.llamadas[nombre] = args
            return True

        return registrar


def controlador(archivo):
    vista = VistaFalsa()
    servicio = ServicioCroquis(LectorCapas(), RenderizadorMatplotlib())
    control = ControladorCroquis(vista, servicio)
    control.cargar_archivo(archivo)
    return vista, control


def test_controlador_detecta_y_genera(archivo):
    vista, control = controlador(archivo)
    assert vista.llamadas["configurar_unidad"][1] == "CODIGO"
    cantidad, detalle = vista.llamadas["mostrar_unidades"]
    assert cantidad == 4 and "1 polígono de zonas comunes" in detalle

    control.generar("IDENTIFICADOR", "PLANTA", campo_unidad="CODIGO", por_unidad=True)
    assert "4 croquis generados (4 de unidades prediales)" in vista.llamadas["mostrar_estado"][0]

    control.cambiar_campo_unidad("(Ninguno)")
    assert vista.llamadas["mostrar_unidades"][0] == 0


def test_lote_por_unidad(archivo, tmp_path):
    class Sincrono:
        def ejecutar(self, trabajo, al_terminar, al_fallar, al_progresar=None):
            al_terminar(trabajo(lambda _f: None))

    _, control = controlador(archivo)
    vista = VistaFalsa()
    masivo = ControladorMasivo(
        vista,
        ServicioLote(LectorCapas(), RenderizadorMatplotlib()),
        Sincrono(),
        # La casilla de «Generador» está sin marcar: el modo del lote manda.
        lambda: control.configuracion("IDENTIFICADOR", "PLANTA", campo_unidad="CODIGO"),
    )
    masivo.capa_cargada(control.estado.capa)
    assert vista.llamadas["configurar_unidades"] == (4, True)
    assert vista.llamadas["mostrar_ejemplo"] == (C,)
    masivo.generar(POR_UNIDAD, None, None, None, str(tmp_path / "salida"), "PNG")
    nombres = sorted(p.stem for p in (tmp_path / "salida").glob("*.png"))
    assert nombres == [C, A, B, OTRA_TORRE]
    resumen = (tmp_path / "salida" / "resumen_croquis.csv").read_text(encoding="utf-8-sig")
    assert resumen.count("unidad predial") == 4


def test_lote_la_referencia_sale_de_toda_la_capa_y_lo_demas_queda_suelto():
    c = capa([(A, 2, (0, 0, 8, 6)), (B, 2, (10, 0, 18, 6)), (FORMAL, 1, (30, 0, 38, 6))])
    plan, sueltas = plan_por_unidad(c, "CODIGO")
    assert [g.nombre for g in plan] == [A, B]
    assert sueltas == [2]
    servicio = ServicioLote(LectorCapas(), RenderizadorMatplotlib())
    (croquis,) = servicio.construcciones(c, plan[0], seleccion())
    assert len(croquis.referencia) == 1
    # Por construcción, un grupo mixto lleva sus unidades y sus formales.
    mixto = servicio.construcciones(c, GrupoLote("x", (0, 1, 2)), seleccion())
    assert [x.es_unidad for x in mixto] == [True, True, False]
