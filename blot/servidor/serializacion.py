"""El estado del jugador a JSON y de vuelta.

Se guía por las anotaciones de las dataclasses, así un campo nuevo en
`estado.py` se guarda sin tocar este archivo. JSON no tiene fechas, tuplas,
conjuntos ni claves enteras: las fechas van en ISO 8601, las tuplas y los
conjuntos como listas y las claves se convierten según el tipo anotado.
"""

from __future__ import annotations

import dataclasses
import types
import typing
from datetime import date, datetime
from functools import cache
from typing import Any

from blot.reglas.estado import Jugador

VERSION = 1  # sube si cambia el formato de forma incompatible


@cache
def _campos(cls: type) -> dict[str, Any]:
    return typing.get_type_hints(cls)


def a_json(valor: Any) -> Any:
    """Cualquier valor del estado → algo que json.dumps acepta."""
    if dataclasses.is_dataclass(valor):
        return {f.name: a_json(getattr(valor, f.name)) for f in dataclasses.fields(valor)}
    if isinstance(valor, datetime | date):
        return valor.isoformat()
    if isinstance(valor, tuple | list):
        return [a_json(v) for v in valor]
    if isinstance(valor, frozenset | set):
        return sorted(a_json(v) for v in valor)
    if isinstance(valor, dict):
        return {str(k): a_json(v) for k, v in valor.items()}
    return valor


def de_json(tipo: Any, dato: Any) -> Any:
    """Reconstruye un valor del tipo anotado a partir de lo que dejó `a_json`."""
    origen = typing.get_origin(tipo)
    args = typing.get_args(tipo)
    if origen in (typing.Union, types.UnionType):  # X | None
        if dato is None:
            return None
        return de_json(next(a for a in args if a is not type(None)), dato)
    if dataclasses.is_dataclass(tipo):
        campos = _campos(tipo)
        return tipo(**{k: de_json(campos[k], v) for k, v in dato.items() if k in campos})
    if origen is tuple:
        return tuple(de_json(args[0], v) for v in dato)
    if origen is frozenset:
        return frozenset(de_json(args[0], v) for v in dato)
    if origen is dict:
        return {de_json(args[0], k): de_json(args[1], v) for k, v in dato.items()}
    if tipo is datetime:
        return datetime.fromisoformat(dato)
    if tipo is date:
        return date.fromisoformat(dato)
    if tipo is int:
        return int(dato)
    if tipo is float:
        return float(dato)
    return dato


def jugador_a_json(j: Jugador) -> dict:
    return {"_v": VERSION, **a_json(j)}


def jugador_de_json(dato: dict) -> Jugador:
    dato = {k: v for k, v in dato.items() if k != "_v"}
    return de_json(Jugador, dato)
