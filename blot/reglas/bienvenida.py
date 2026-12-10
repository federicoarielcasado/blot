"""Bienvenida guiada: unos 15 minutos que recorren todo el juego.

Los pasos están en `parametros.toml` y se avanzan de a uno, cuando el jugador
hizo lo que pide cada paso. La guía no bloquea nada: el jugador puede hacer
cualquier otra cosa mientras tanto, y puede saltarla entera.

La pelea de práctica usa la misma pelea por rondas que el PvP, contra un
rival que no existe: no gasta energía ni objetos y no cuenta para nada.
"""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import datetime

from blot.reglas import combate
from blot.reglas.combate import Lado, Pelea
from blot.reglas.estado import AccionInvalida, Jugador, Practica, ReglaDefensa, RondaPractica
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar
from blot.reglas.trabajos import encolar


def pasos(p: dict) -> list[str]:
    return p["bienvenida"]["pasos"]


def pendiente(j: Jugador, paso: str, p: dict) -> str | None:
    """Qué le falta al jugador para cumplir el paso, o None si ya lo cumplió."""
    b = p["bienvenida"]
    if paso == "organizacion" and not j.nombre:
        return "falta fundar la organización"
    if paso == "primer_trabajo" and j.maestria.get(b["primer_trabajo"], 0) < 1:
        return "falta terminar el primer trabajo"
    if paso == "cadena" and j.punto_de_venta is None:
        return "falta abrir el punto de venta"
    if paso == "secuaz" and not j.secuaces:
        return "falta contratar a un secuaz"
    if paso == "pelea" and (j.practica is None or j.practica.final is None):
        return "falta terminar la pelea de práctica"
    if paso == "defensa" and not j.defensa:
        return "falta programar la defensa"
    return None


def siguiente(j: Jugador, *, params: dict | None = None) -> Jugador:
    """Pasa al paso que sigue si el actual está cumplido; después del último, termina."""
    p = params or cargar()
    if j.bienvenida is None:
        raise AccionInvalida("la bienvenida ya terminó")
    falta = pendiente(j, j.bienvenida, p)
    if falta is not None:
        raise AccionInvalida(falta)
    lista = pasos(p)
    i = lista.index(j.bienvenida) + 1
    if i == len(lista):
        return saltar(j)  # terminó: la pelea de práctica ya no hace falta
    return replace(j, bienvenida=lista[i])


def saltar(j: Jugador) -> Jugador:
    """Deja la bienvenida de lado; se puede seguir jugando igual."""
    return replace(j, bienvenida=None, practica=None)


def _en_paso(j: Jugador, paso: str) -> None:
    if j.bienvenida != paso:
        raise AccionInvalida("eso es parte de otro paso de la bienvenida")


# --- Primer trabajo -------------------------------------------------------


def primer_trabajo(
    j: Jugador, ahora: datetime, rng: random.Random, *, params: dict | None = None
) -> Jugador:
    """Encola el trabajo guiado, que esa única vez dura un minuto."""
    p = params or cargar()
    _en_paso(j, "primer_trabajo")
    nombre = p["bienvenida"]["primer_trabajo"]
    if any(t.nombre == nombre for t in j.trabajos):
        raise AccionInvalida("el primer trabajo ya está en marcha")
    return encolar(j, nombre, ahora, rng, acelerado=True, params=p)


# --- Pelea de práctica ----------------------------------------------------


def empezar_practica(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Arma la pelea con la banda en casa y un rival más débil."""
    p = params or cargar()
    _en_paso(j, "pelea")
    if j.practica is not None and j.practica.final is None:
        raise AccionInvalida("la pelea de práctica ya empezó")
    j = avanzar(j, ahora, params=p)
    miembros = combate.miembros_en_casa(j, ahora) or [0]
    poder = combate.poder_banda(j, miembros, "frontal", p)
    salud = p["salud"]["maximo"]
    return replace(j, practica=Practica(
        poder_propio=poder,
        poder_rival=poder * p["bienvenida"]["poder_rival_practica"],
        salud_propia=salud,
        salud_rival=salud,
        objetos={o: j.inventario.get(o, 0) for o in combate.OBJETOS_PELEA if j.inventario.get(o, 0) > 0},
    ))


def ronda_practica(
    j: Jugador,
    accion: str,
    rng: random.Random,
    *,
    objeto: str | None = None,
    params: dict | None = None,
) -> Jugador:
    """Una ronda contra el rival de práctica, con las mismas reglas que una pelea de verdad."""
    p = params or cargar()
    _en_paso(j, "pelea")
    pr = j.practica
    if pr is None:
        raise AccionInvalida("la pelea de práctica no empezó")
    if pr.final is not None:
        raise AccionInvalida("la pelea de práctica ya terminó")
    disponibles = {o: n - pr.usados.get(o, 0) for o, n in pr.objetos.items()}
    pelea = Pelea(
        "ataque", None,
        Lado("practica", pr.poder_propio, pr.salud_propia, disponibles, (), dict(pr.usados)),
        Lado("rival", pr.poder_rival, pr.salud_rival, {}, (), {}),
        (),
    )
    pelea = combate.jugar_ronda(pelea, accion, rng, objeto=objeto, params=p)
    ronda = pelea.rondas[-1]
    return replace(j, practica=replace(
        pr,
        salud_propia=pelea.atacante.salud,
        salud_rival=pelea.defensor.salud,
        usados=dict(pelea.atacante.usados),
        rondas=pr.rondas + (RondaPractica(len(pr.rondas) + 1, accion, objeto, ronda.gano_atacante),),
        final=pelea.final,
    ))


# --- Defensa --------------------------------------------------------------


def regla_propuesta(p: dict) -> ReglaDefensa:
    r = p["bienvenida"]["regla_propuesta"]
    return ReglaDefensa(r["condicion"], r["accion"])
