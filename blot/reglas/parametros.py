"""Carga de los parámetros del juego desde datos/parametros.toml."""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

RUTA_POR_DEFECTO = Path(__file__).resolve().parents[2] / "datos" / "parametros.toml"


@lru_cache(maxsize=None)
def cargar(ruta: str | Path = RUTA_POR_DEFECTO) -> dict[str, Any]:
    """Lee el archivo de parámetros y lo devuelve como diccionario."""
    with open(ruta, "rb") as f:
        return tomllib.load(f)
