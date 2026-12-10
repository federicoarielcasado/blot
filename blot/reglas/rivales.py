"""Lo que ve un jugador antes de atacar y la lista de rivales sugeridos.

Siempre visible: nivel, marca de «atacado hace poco» y tamaño de la banda.
Aproximado: la salud por franjas y la probabilidad de ganar como un rango.
Lo exacto (salud, probabilidad, equipo) queda para el espionaje, en la fase 2.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime

from blot.reglas.combate import (
    NEGOCIOS_CON_PLATA,
    en_rango,
    es_novato,
    es_venganza,
    miembros_en_casa,
    motivo_no_puede_atacar,
    poder_banda,
    poder_guardia,
    probabilidad_victoria,
)
from blot.reglas.estado import Jugador
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar


def probabilidad_estimada(
    atacante: Jugador, defensor: Jugador, ahora: datetime, negocio: str | None, p: dict
) -> tuple[float, str]:
    """La mejor probabilidad de ganar que tiene el atacante y con qué enfoque.

    Cuenta lo que se ve: la banda en casa del rival o el guardia del negocio.
    No cuenta las reglas de defensa (llamar a la banda, resguardar la caja),
    que el atacante no conoce.
    """
    if negocio is None:
        defensa = poder_banda(defensor, miembros_en_casa(defensor, ahora), None, p)
    else:
        n = defensor.negocio(negocio)
        if n is None or not n.defendido(ahora):
            return 1.0, "frontal"
        defensa = poder_guardia(n, p)
    miembros = miembros_en_casa(atacante, ahora)
    return max(
        (probabilidad_victoria(poder_banda(atacante, miembros, e, p), defensa, params=p), e)
        for e in p["combate"]["enfoques"]
    )


def rango_probabilidad(prob: float, p: dict) -> tuple[float, float]:
    """El tramo de la grilla en que cae la probabilidad, por ejemplo (0.60, 0.75)."""
    ancho = p["pvp"]["ancho_probabilidad"]
    piso = min(math.floor(prob / ancho + 1e-9) * ancho, 1 - ancho)
    return round(piso, 4), round(min(piso + ancho, 1.0), 4)


def franja_salud(j: Jugador, p: dict) -> str:
    """intacto, golpeado o malherido."""
    intacto, golpeado = p["pvp"]["franjas_salud"]
    parte = j.salud / p["salud"]["maximo"]
    if parte >= intacto:
        return "intacto"
    return "golpeado" if parte >= golpeado else "malherido"


@dataclass(frozen=True)
class VistaRival:
    id: str
    es_ia: bool
    nivel: int
    marcado: bool              # «atacado hace poco»
    banda: int                 # el jefe más los secuaces
    salud: str                 # franja
    probabilidad: tuple[float, float]
    golpes: dict[str, tuple[float, float]]  # negocio → rango de probabilidad del golpe
    con_guardia: dict[str, bool]            # negocio → si tiene guardia
    venganza: bool
    motivo: str | None         # por qué no se lo puede atacar ahora, o None


def ver_rival(
    atacante: Jugador, defensor: Jugador, ahora: datetime, *, params: dict | None = None
) -> VistaRival:
    """La ficha del rival tal como la ve el atacante."""
    p = params or cargar()
    atacante = avanzar(atacante, ahora, params=p)
    defensor = avanzar(defensor, ahora, params=p)
    prob, _ = probabilidad_estimada(atacante, defensor, ahora, None, p)
    golpes, guardias = {}, {}
    for tipo in NEGOCIOS_CON_PLATA:
        if defensor.negocio(tipo) is None:
            continue
        golpes[tipo] = rango_probabilidad(probabilidad_estimada(atacante, defensor, ahora, tipo, p)[0], p)
        guardias[tipo] = defensor.negocio(tipo).tiene_guardia
    return VistaRival(
        id=defensor.id,
        es_ia=defensor.es_ia,
        nivel=defensor.nivel,
        marcado=defensor.marca_hasta is not None and defensor.marca_hasta > ahora,
        banda=1 + len(defensor.secuaces),
        salud=franja_salud(defensor, p),
        probabilidad=rango_probabilidad(prob, p),
        golpes=golpes,
        con_guardia=guardias,
        venganza=es_venganza(atacante, defensor, ahora),
        motivo=motivo_no_puede_atacar(atacante, defensor, ahora, None, p),
    )


def atacables(atacante: Jugador, rivales: list[Jugador], ahora: datetime, p: dict) -> list[Jugador]:
    """Los rivales que se pueden elegir como blanco: en rango (o venganza) y sin protección."""
    return [
        r for r in rivales
        if r.id != atacante.id
        and not es_novato(r, ahora, p)
        and (en_rango(atacante, r, p) or es_venganza(atacante, r, ahora))
    ]


def sugeridos(
    atacante: Jugador,
    rivales: list[Jugador],
    ahora: datetime,
    rng: random.Random,
    *,
    params: dict | None = None,
) -> list[str]:
    """Hasta 5 rivales atacables, al azar.

    La lista se renueva cada hora: el servidor pasa un `rng` sembrado con el
    jugador y la hora (ver `hora_de_sugeridos`), así es la misma toda la hora.
    """
    p = params or cargar()
    candidatos = sorted(atacables(atacante, rivales, ahora, p), key=lambda r: r.id)
    n = min(p["pvp"]["rivales_sugeridos"], len(candidatos))
    return [r.id for r in rng.sample(candidatos, n)]


def hora_de_sugeridos(ahora: datetime) -> datetime:
    """El comienzo de la hora: la lista de sugeridos cambia cuando cambia esto."""
    return ahora.replace(minute=0, second=0, microsecond=0)
