"""Calibración del guardia: golpes de una banda contra un guardia del mismo nivel.

Toma al casual al cierre de cada día de una temporada simulada y lo enfrenta
consigo mismo: la banda completa y descansada ataca el punto de venta de un
rival idéntico, que tiene el guardia armado como lo dejó la política. Mide
cuántas veces gana el defensor con el guardia solo y llamando a la banda
(con toda la banda en casa).
"""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import timedelta

from blot.reglas.combate import cerrar, iniciar
from blot.reglas.estado import Jugador, ReglaDefensa
from blot.reglas.parametros import cargar
from blot.reglas.progresion import energia_maxima
from blot.sim.mundo import pelear, probabilidad
from blot.sim.simulacion import perfiles, simular

SOLO: tuple[ReglaDefensa, ...] = ()
CON_BANDA = (ReglaDefensa("en_negocio", "llamar_banda"),)


def _descansado(j: Jugador, id_: str, p: dict) -> Jugador:
    """Sin trabajos, sin heridos, con salud y energía llenas."""
    return replace(
        j, id=id_, es_ia=True, protegido=False, trabajos=(), historial=(), marca_hasta=None,
        salud=float(p["salud"]["maximo"]), energia=energia_maxima(j, p),
        secuaces=tuple(replace(s, herido_hasta=None) for s in j.secuaces),
    )


def tasas_guardia(params: dict | None = None, *, semillas: int = 3, peleas: int = 40,
                  desde_dia: int = 3) -> dict[str, float]:
    """Proporción de golpes que gana el defensor, solo y con la banda."""
    p = params or cargar()
    rng = random.Random(0)
    ganadas = {"solo": 0, "con_banda": 0}
    total = 0
    for semilla in range(semillas):
        res = simular(perfiles(p)["casual"], semilla=semilla, params=p)
        for j in res.estados[desde_dia - 1:]:
            pv = j.punto_de_venta
            if pv is None or not pv.tiene_guardia:
                continue
            ahora = j.actualizado
            pv = replace(pv, guardia_hasta=ahora + timedelta(days=1), guardia_herido_hasta=None)
            atk = _descansado(j, "atk", p)
            for clave, reglas in (("solo", SOLO), ("con_banda", CON_BANDA)):
                de = replace(_descansado(j, "def", p), punto_de_venta=pv, defensa=reglas)
                _, enfoque = probabilidad(atk, de, ahora, "punto_de_venta", p)
                for _ in range(peleas):
                    a, d, pelea = iniciar(atk, de, ahora, enfoque=enfoque,
                                          negocio="punto_de_venta", params=p)
                    pelea = pelear(pelea, rng, p)
                    _, _, r = cerrar(a, d, pelea, ahora, rng, params=p)
                    ganadas[clave] += r.final in ("gana_defensor", "escape")
            total += peleas
    return {k: v / total for k, v in ganadas.items()} if total else {}
