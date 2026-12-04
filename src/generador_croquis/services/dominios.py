# ==============================================================================
# Archivo  : src/generador_croquis/services/dominios.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.0.0 | 2026-12-04 | Creación. Capas exportadas sin dominios: detecta un
#          |            | campo con códigos sin descripción, mide cuántos
#          |            | reconoce un dominio y lo aplica a la capa.
# ==============================================================================
"""Dominios aplicados por el usuario a capas que no los traen (p. ej. ``USO = 11``)."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping

from generador_croquis.domain.models import CapaCargada, codigo_texto


def codigos_sin_dominio(capa: CapaCargada, campo: str | None) -> list[str]:
    """Códigos distintos de ``campo`` si son números sin dominio; si no, lista vacía.

    Un campo de texto (``Residencial``…) o con dominio no necesita uno.
    """
    if not campo or campo not in capa.gdf.columns or capa.dominios.get(campo):
        return []
    codigos = {c for v in capa.gdf[campo].dropna().unique() if (c := codigo_texto(v))}
    if not codigos or not all(c.lstrip("-").isdigit() for c in codigos):
        return []
    return sorted(codigos, key=int)


def reconocidos(codigos: list[str], dominio: Mapping[str, str]) -> int:
    """Cuántos de ``codigos`` tienen descripción en ``dominio``."""
    return sum(c in dominio for c in codigos)


def texto_reconocidos(n: int, total: int) -> str:
    """«3 de 5 códigos» / «1 de 1 código»."""
    return f"{n} de {total} código{'' if total == 1 else 's'}"


def aplicar_dominio(
    capa: CapaCargada, campo: str, dominio: Mapping[str, str], origen: str
) -> CapaCargada:
    """Copia de la capa con ``dominio`` aplicado a ``campo``."""
    codigos = codigos_sin_dominio(capa, campo)
    descripcion = f"{origen} ({texto_reconocidos(reconocidos(codigos, dominio), len(codigos))})"
    return dataclasses.replace(
        capa,
        dominios={**capa.dominios, campo: dict(dominio)},
        dominios_externos={**capa.dominios_externos, campo: descripcion},
    )
