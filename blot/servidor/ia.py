"""Los rivales de la IA en el servidor.

Juegan con la misma política que en la simulación (`sim.simulacion.sesion`
y `sim.mundo.blancos`), así lo que se calibró es lo que corre. Cada rival
entra de 1 a 3 veces por día a horas al azar dentro del horario; las horas
de cada día salen de un rng sembrado con su id y la fecha, así no hace falta
guardarlas y un reinicio del servidor no las cambia.

Una sesión de la IA bloquea a todos los jugadores un instante (son unos 35 y
la sesión tarda milisegundos): así elige blanco con el estado al día y la
pelea se resuelve entera, sin rondas a mitad. No ataca a nadie que esté en
otra pelea; si la IA misma está peleando, entra más tarde.
"""

from __future__ import annotations

import random
import secrets
from datetime import datetime, time, timedelta
from types import SimpleNamespace

from blot.reglas.combate import cerrar, iniciar, programar_defensa
from blot.reglas.estado import Jugador, nuevo_jugador
from blot.reglas.organizacion import identidad_ia
from blot.reglas.temporada import fecha_local, zona
from blot.reglas.tiempo import avanzar
from blot.servidor import pvp
from blot.servidor.cambios import describir, foto
from blot.servidor.repositorio import Repositorio
from blot.sim.mundo import ATAQUES_POR_SESION, DEFENSA, _reponer, blancos, pelear
from blot.sim.simulacion import energia_reservada, horas_del_dia, perfiles, sesion

REINTENTO = timedelta(minutes=5)  # si la IA está en una pelea, vuelve a probar


def perfil(p: dict):
    return perfiles(p)["ia"]


def horas(id: str, dia, p: dict) -> list[datetime]:
    """Las entradas de un rival en un día local."""
    rng = random.Random(f"{id}|{dia.isoformat()}")
    base = datetime.combine(dia, time(0), zona(p))
    return [base + timedelta(hours=h) for h in horas_del_dia(perfil(p), rng, p)]


def proxima_sesion(id: str, despues: datetime, p: dict) -> datetime:
    dia = fecha_local(despues, p)
    for _ in range(3):
        futuras = [h for h in horas(id, dia, p) if h > despues]
        if futuras:
            return futuras[0]
        dia += timedelta(days=1)
    raise AssertionError("un rival de la IA sin entradas en tres días")


def poblar(repo: Repositorio, cantidad: int, ahora: datetime, rng: random.Random, p: dict) -> list[str]:
    """Crea los rivales con nombre, emblema, retrato y defensa programada, y les da agenda."""
    todos = repo.todos()
    nombres = {j.nombre for j in todos if j.nombre}
    emblemas = {j.emblema for j in todos if j.emblema}
    creados = []
    for _ in range(cantidad):
        j = nuevo_jugador(ahora, id=f"ia-{secrets.token_hex(4)}", es_ia=True, params=p)
        j = identidad_ia(j, rng, nombres_ocupados=nombres, emblemas_ocupados=emblemas, params=p)
        j = programar_defensa(j, list(DEFENSA), params=p)
        nombres.add(j.nombre)
        emblemas.add(j.emblema)
        repo.agregar(j)
        repo.agendar(j.id, proxima_sesion(j.id, ahora, p))
        creados.append(j.id)
    return creados


def _atacar(j: Jugador, mundo: SimpleNamespace, ahora: datetime, rng: random.Random,
            p: dict) -> Jugador:
    """El paso de PvP de la sesión, como en la simulación."""
    j = _reponer(j, ahora, perfil(p), p)
    c = p["combate"]
    for _ in range(ATAQUES_POR_SESION):
        guardar = energia_reservada(j, perfil(p), p)
        opciones = [
            o for o in blancos(mundo, j, ahora, p)
            if j.energia - (c["energia_golpe"] if o[2] else c["energia_ataque"]) >= guardar
        ]
        if not opciones:
            break
        _, id_, negocio, _, enfoque = opciones[0]
        j, d, pelea = iniciar(j, mundo.jugadores[id_], ahora, enfoque=enfoque, negocio=negocio,
                              params=p)
        pelea = pelear(pelea, rng, p)
        j, d, r = cerrar(j, d, pelea, ahora, rng, params=p)
        mundo.jugadores[id_] = d
        mundo.cambiados.add(id_)
        mundo.ataques.append({"rival": id_, "negocio": negocio, "final": r.final, "botin": r.botin})
    return j


def jugar_sesion(repo: Repositorio, id: str, ahora: datetime, rng: random.Random,
                 p: dict) -> dict | None:
    """Una entrada de un rival: qué cambió y sus ataques, o None si no pudo jugar (estaba peleando)."""
    ids = repo.ids()
    with repo.bloquear(*ids) as lote:
        en_curso = pvp.al_dia(lote, ahora, rng, p)
        if id in en_curso:
            return None
        libres = {i: lote[i] for i in ids if i not in en_curso and i != id}
        mundo = SimpleNamespace(jugadores=libres, cambiados=set(), ataques=[])
        antes = avanzar(lote[id], ahora, params=p)
        j = sesion(lote[id], ahora, rng, perfil(p), p, [],
                   pvp=lambda j, t: _atacar(j, mundo, t, rng, p))
        lote.guardar(j)
        for otro in mundo.cambiados:
            lote.guardar(mundo.jugadores[otro])
    return {"ataques": mundo.ataques, "cambios": describir(antes, j),
            "antes": foto(antes), "despues": foto(j)}


def correr(repo: Repositorio, ahora: datetime, rng: random.Random,
           p: dict) -> list[tuple[str, dict]]:
    """Juega las sesiones que ya tocaban y agenda las siguientes.

    Devuelve (rival, lo que hizo) por cada sesión jugada.
    """
    jugadas = []
    for id in repo.agenda_vencida(ahora):
        hizo = jugar_sesion(repo, id, ahora, rng, p)
        if hizo is None:
            repo.agendar(id, ahora + REINTENTO)
            continue
        jugadas.append((id, hizo))
        repo.agendar(id, proxima_sesion(id, ahora, p))
    return jugadas
