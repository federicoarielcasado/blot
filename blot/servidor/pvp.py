"""La pelea por rondas en el servidor.

La pelea vive en la base entre ronda y ronda. Mientras dura, ninguno de los
dos jugadores puede hacer otra cosa: así el botín se calcula sobre lo que
había al empezar y nadie lava a mitad de una pelea. Si el atacante deja de
jugar, después de unos minutos la pelea se resuelve sola, atacando sin
objetos, para que el defensor no quede trabado.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from blot.reglas.combate import Pelea, Resultado, cerrar, jugar_ronda
from blot.reglas.estado import Jugador
from blot.servidor.repositorio import Lote, PeleaGuardada
from blot.servidor.serializacion import a_json

MAX_RONDAS = 500  # resguardo: con 25 de daño por ronda una pelea dura bastante menos


def vencida(pg: PeleaGuardada, ahora: datetime, p: dict) -> bool:
    return ahora - pg.ultima > timedelta(minutes=p["pvp"]["pelea_minutos"])


def resolver_sola(pelea: Pelea, rng: random.Random, p: dict) -> Pelea:
    for _ in range(MAX_RONDAS):
        if pelea.final is not None:
            return pelea
        pelea = jugar_ronda(pelea, "atacar", rng, params=p)
    raise AssertionError("la pelea no terminó")


def terminar(lote: Lote, atacante: Jugador, defensor: Jugador, pelea: Pelea, ahora: datetime,
             rng: random.Random, p: dict) -> Resultado:
    """Cierra una pelea terminada: aplica el resultado y la saca de la base."""
    a, d, resultado = cerrar(atacante, defensor, pelea, ahora, rng, params=p)
    lote.guardar(a)
    lote.guardar(d)
    lote.borrar_pelea(atacante.id)
    return resultado


def al_dia(lote: Lote, ahora: datetime, rng: random.Random, p: dict) -> dict[str, PeleaGuardada]:
    """Resuelve las peleas vencidas de los bloqueados y devuelve las que siguen en curso."""
    en_curso = {}
    for id in list(lote.jugadores):
        pg = lote.pelea(id)
        if pg is None:
            continue
        if vencida(pg, ahora, p) and {pg.atacante, pg.defensor} <= set(lote.jugadores):
            pelea = resolver_sola(pg.pelea, rng, p)
            terminar(lote, lote[pg.atacante], lote[pg.defensor], pelea, ahora, rng, p)
            continue
        en_curso[id] = pg
    return en_curso


def vista_pelea(pg: PeleaGuardada, quien: str) -> dict:
    """El atacante ve su lado entero y solo la salud del rival; el defensor, lo mismo al revés."""
    pelea = pg.pelea
    propio, rival = ((pelea.atacante, pelea.defensor) if quien == pg.atacante
                     else (pelea.defensor, pelea.atacante))
    return {
        "rol": "atacante" if quien == pg.atacante else "defensor",
        "atacante": pg.atacante,
        "defensor": pg.defensor,
        "tipo": pelea.tipo,
        "negocio": pelea.negocio,
        "propio": {"salud": propio.salud, "objetos": propio.objetos, "usados": propio.usados},
        "rival": {"salud": rival.salud},
        # Sin la probabilidad de cada ronda: con ella se deduciría el poder exacto del rival.
        "rondas": [{k: v for k, v in r.items() if k != "probabilidad"} for r in a_json(pelea.rondas)],
        "final": pelea.final,
    }
