# ==============================================================================
# Archivo  : src/generador_croquis/domain/__init__.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.5.0 | 2026-12-04 | Exporta GrupoLote, OrigenCapa, PasoSeleccion y
#          |            | ResultadoLote.
#   v1.4.0 | 2026-11-05 | Exporta SignificadoPisos.
#   v1.3.0 | 2026-11-05 | Exporta GrupoPiso.
#   v1.2.0 | 2026-11-05 | Exporta Lado, OpcionesAcotado y OpcionInvalidaError
#          |            | (Cota se elimina).
#   v1.1.0 | 2026-11-05 | Exporta Version y las entidades de actualización.
#   v1.0.0 | 2026-11-05 | Creación. Expone el modelo de datos y las excepciones
#          |            | del dominio.
# ==============================================================================
"""Capa de dominio: entidades y excepciones, sin dependencias de UI."""

from generador_croquis.domain.exceptions import (
    ActualizacionError,
    ArchivoInvalidoError,
    CapaSinPoligonosError,
    CroquisError,
    FormatoNoSoportadoError,
    OpcionInvalidaError,
    OperacionCanceladaError,
)
from generador_croquis.domain.models import (
    CapaCargada,
    Construccion,
    Descarga,
    GrupoLote,
    GrupoPiso,
    InfoRelease,
    Lado,
    OpcionesAcotado,
    OrigenCapa,
    PasoSeleccion,
    ResultadoActualizacion,
    ResultadoLote,
    ResumenCapa,
    SeleccionCampos,
    SignificadoPisos,
)
from generador_croquis.domain.version import Version

__all__ = [
    "ActualizacionError",
    "ArchivoInvalidoError",
    "CapaCargada",
    "CapaSinPoligonosError",
    "Construccion",
    "CroquisError",
    "Descarga",
    "FormatoNoSoportadoError",
    "GrupoLote",
    "GrupoPiso",
    "InfoRelease",
    "Lado",
    "OpcionInvalidaError",
    "OpcionesAcotado",
    "OperacionCanceladaError",
    "OrigenCapa",
    "PasoSeleccion",
    "ResultadoActualizacion",
    "ResultadoLote",
    "ResumenCapa",
    "SeleccionCampos",
    "SignificadoPisos",
    "Version",
]
