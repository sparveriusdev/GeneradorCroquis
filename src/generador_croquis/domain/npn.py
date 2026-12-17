# ==============================================================================
# Archivo  : src/generador_croquis/domain/npn.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.1.0 | 2026-12-17 | Propiedad horizontal (posición 22 = 9) y condominios
#          |            | (8): UnidadPredial con predio, torre (23-24), piso
#          |            | (25-26) y unidad (27-30). nivel_piso(): los pisos
#          |            | 90 a 99 son sótanos (99 = sótano 1).
#   v1.0.0 | 2026-11-20 | Creación. Número predial nacional (NPN) de 30
#          |            | caracteres: la posición 22 (condición de propiedad)
#          |            | igual a 2 indica una informalidad; las posiciones
#          |            | 18-21 identifican su predio (p. ej. P001).
# ==============================================================================
"""Reglas del número predial nacional (NPN) del catastro colombiano.

Estructura (30 caracteres): departamento (2), municipio (3), zona (2), sector (2), comuna (2),
barrio (2), manzana o vereda (4), terreno (4), condición de propiedad (1), edificio (2),
piso (2) y unidad predial (4). Una informalidad (mejora sobre un predio ajeno) lleva un 2 en
la condición de propiedad y, en el lugar del terreno, su propio número (p. ej. ``P001``). Con un
9 (propiedad horizontal) o un 8 (condominio), las últimas 4 posiciones son la unidad predial;
``0000`` es el predio matriz o una zona común. Esas 4 posiciones no bastan por sí solas: también
hay informalidades que terminan en ``0001``.
"""

from __future__ import annotations

from dataclasses import dataclass

LONGITUD_NPN = 30
POSICION_CONDICION = 22  # 1 = primer carácter
CONDICION_INFORMAL = "2"
CONDICION_PH = "9"
CONDICION_CONDOMINIO = "8"
_TERRENO = slice(17, 21)  # posiciones 18 a 21


def es_npn(valor: object) -> bool:
    """True si ``valor`` tiene la forma de un NPN (30 caracteres, condición numérica)."""
    if not isinstance(valor, str):
        return False
    texto = valor.strip()
    return (
        len(texto) == LONGITUD_NPN
        and texto[:5].isdigit()
        and texto[POSICION_CONDICION - 1].isdigit()
    )


def es_informal(valor: object) -> bool:
    """True si el NPN indica una informalidad (condición de propiedad = 2)."""
    return es_npn(valor) and str(valor).strip()[POSICION_CONDICION - 1] == CONDICION_INFORMAL


def predio_informal(valor: object) -> str | None:
    """Número del predio informal (p. ej. ``P001``) o None si el NPN no es de una informalidad."""
    return str(valor).strip()[_TERRENO] if es_informal(valor) else None


def nivel_piso(piso: int) -> int:
    """Nivel respecto al suelo: 99 → -1 (sótano 1), 98 → -2… 90 → -10; el resto, igual."""
    return piso - 100 if 90 <= piso <= 99 else piso


def _piso_npn(texto: str) -> int | None:
    return nivel_piso(int(texto)) if texto.isdigit() and int(texto) else None


@dataclass(frozen=True)
class UnidadPredial:
    """Un polígono de propiedad horizontal o condominio: su unidad predial o zona común."""

    codigo: str  # identifica la unidad en toda la capa (el NPN completo, si lo hay)
    numero: str  # p. ej. «0001»; solo ceros = zona común
    predio: str = ""  # NPN hasta la condición de propiedad (22 posiciones)
    torre: str | None = None  # None si no se conoce o es «00»
    piso: int | None = None  # nivel según el NPN (sótanos < 0); None si es «00»
    condominio: bool = False

    @property
    def es_comun(self) -> bool:
        return not self.numero.strip("0")

    @property
    def terreno(self) -> str | None:
        """Número del terreno en el NPN, p. ej. «P001»."""
        return self.predio[_TERRENO] or None


def unidad_predial(valor: object) -> UnidadPredial | None:
    """Unidad predial de un NPN de propiedad horizontal o condominio; None en otro caso."""
    if not es_npn(valor):
        return None
    npn = str(valor).strip()
    condicion = npn[POSICION_CONDICION - 1]
    if condicion not in (CONDICION_PH, CONDICION_CONDOMINIO):
        return None
    torre, piso = npn[22:24], npn[24:26]
    return UnidadPredial(
        codigo=npn,
        numero=npn[26:],
        predio=npn[:POSICION_CONDICION],
        torre=torre if torre.strip("0") else None,
        piso=_piso_npn(piso),
        condominio=condicion == CONDICION_CONDOMINIO,
    )


def unidad_por_numero(numero: str | None, npn: object) -> UnidadPredial | None:
    """Unidad a partir de un campo que solo trae su número (p. ej. «301»).

    El predio, la torre y el piso salen del NPN del mismo polígono, si lo tiene. Sin número
    es una zona común; una informalidad nunca es una unidad predial.
    """
    if es_informal(npn):
        return None
    numero = (numero or "").strip() or "0"
    if not es_npn(npn):
        return UnidadPredial(codigo=numero, numero=numero)
    texto = str(npn).strip()
    torre, piso = texto[22:24], texto[24:26]
    return UnidadPredial(
        codigo=f"{texto[:24]}_{numero}",
        numero=numero,
        predio=texto[:POSICION_CONDICION],
        torre=torre if torre.strip("0") else None,
        piso=_piso_npn(piso),
        condominio=texto[POSICION_CONDICION - 1] == CONDICION_CONDOMINIO,
    )
