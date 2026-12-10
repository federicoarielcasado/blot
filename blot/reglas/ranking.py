"""Rankings del MVP: patrimonio y poderío.

La IA aparece en la tabla, marcada, pero no ocupa el podio ni recibe
recompensas: su lugar pasa al siguiente jugador.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from blot.reglas.economia import patrimonio
from blot.reglas.estado import AccionInvalida, Jugador
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar

TIPOS = ("patrimonio", "poderio")


@dataclass(frozen=True)
class Fila:
    posicion: int
    id: str
    valor: float
    es_ia: bool


def valor(j: Jugador, tipo: str, p: dict) -> float:
    if tipo == "patrimonio":
        return patrimonio(j, params=p)
    if tipo == "poderio":
        return round(j.poderio, 1)
    raise AccionInvalida(f"no existe el ranking «{tipo}»")


def hasta(j: Jugador, ahora: datetime, p: dict) -> Jugador:
    """El jugador llevado hasta `ahora`; si ya pasó ese momento (el ranking congelado
    al cierre y un estado guardado después), queda como está."""
    return avanzar(j, ahora, params=p) if j.actualizado <= ahora else j


def tabla(
    jugadores: list[Jugador], tipo: str, ahora: datetime, *, params: dict | None = None
) -> list[Fila]:
    """Todos, de mayor a menor. Los empates comparten posición y se ordenan por id."""
    p = params or cargar()
    valores = sorted(
        ((valor(hasta(j, ahora, p), tipo, p), j) for j in jugadores),
        key=lambda vj: (-vj[0], vj[1].id),
    )
    filas: list[Fila] = []
    for i, (v, j) in enumerate(valores):
        posicion = filas[-1].posicion if filas and filas[-1].valor == v else i + 1
        filas.append(Fila(posicion, j.id, v, j.es_ia))
    return filas


def podio(filas: list[Fila], *, params: dict | None = None) -> list[Fila]:
    """Los primeros jugadores que no son de la IA."""
    p = params or cargar()
    return [f for f in filas if not f.es_ia][: p["ranking"]["podio"]]


def vista(filas: list[Fila], propio: str, *, params: dict | None = None) -> tuple[list[Fila], Fila | None]:
    """Los primeros 50 y, si quedó afuera, la fila propia."""
    p = params or cargar()
    primeros = filas[: p["ranking"]["mostrar"]]
    if any(f.id == propio for f in primeros):
        return primeros, None
    return primeros, next((f for f in filas if f.id == propio), None)
