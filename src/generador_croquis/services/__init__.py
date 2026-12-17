# ==============================================================================
# Archivo  : src/generador_croquis/services/__init__.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.8.0 | 2026-12-17 | Exporta agrupar_unidades.
#   v1.7.0 | 2026-12-04 | Exporta las funciones de dominios aplicados.
#   v1.6.0 | 2026-12-04 | Exporta ServicioLote.
#   v1.5.0 | 2026-11-20 | Exporta detectar_campo_npn.
#   v1.4.0 | 2026-11-06 | Exporta detectar_campo_uso.
#   v1.3.0 | 2026-11-05 | Exporta detectar_significado_pisos.
#   v1.2.0 | 2026-11-05 | calcular_lados / indices_principales reemplazan a
#          |            | calcular_cotas.
#   v1.1.0 | 2026-11-05 | Exporta ServicioActualizaciones.
#   v1.0.0 | 2026-11-05 | Creación. Capa de lógica de negocio.
# ==============================================================================
"""Lógica de negocio: geometría, detección de campos, preparación y agrupación."""

from generador_croquis.services.actualizaciones import ServicioActualizaciones
from generador_croquis.services.agrupacion import agrupar_construcciones, agrupar_unidades
from generador_croquis.services.deteccion_campos import (
    detectar_campo,
    detectar_campo_id,
    detectar_campo_npn,
    detectar_campo_pisos,
    detectar_campo_uso,
    detectar_significado_pisos,
)
from generador_croquis.services.dominios import (
    aplicar_dominio,
    codigos_sin_dominio,
    reconocidos,
)
from generador_croquis.services.geometria import (
    calcular_lados,
    indices_principales,
    poligonos_de,
)
from generador_croquis.services.lote import ServicioLote
from generador_croquis.services.preparacion import preparar_capa
from generador_croquis.services.servicio_croquis import ServicioCroquis

__all__ = [
    "ServicioActualizaciones",
    "ServicioCroquis",
    "ServicioLote",
    "agrupar_construcciones",
    "agrupar_unidades",
    "aplicar_dominio",
    "calcular_lados",
    "codigos_sin_dominio",
    "detectar_campo",
    "detectar_campo_id",
    "detectar_campo_npn",
    "detectar_campo_pisos",
    "detectar_campo_uso",
    "detectar_significado_pisos",
    "indices_principales",
    "poligonos_de",
    "preparar_capa",
    "reconocidos",
]
