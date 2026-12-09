"""Trabajos del puerto: las acciones del jugador.

Encolar, abortar y contestar imprevistos. Lo que pasa solo con el tiempo
(arrancar, vencer un imprevisto, terminar) está en `cola.py` y lo procesa
`tiempo.avanzar`.

Todo el azar de un trabajo se tira al encolar (ver `estado.Dados`), así que el
`rng` entra acá y en ningún otro lado.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import datetime

from blot.reglas import cola, progresion
from blot.reglas.estado import AccionInvalida, Dados, ImprevistoPlan, Jugador, Trabajo
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar


def _elegir(rng: random.Random, opciones: list):
    return opciones[min(int(rng.random() * len(opciones)), len(opciones) - 1)]


def tirar_dados(nombre: str, rng: random.Random, p: dict) -> Dados:
    i = cola.indice(nombre, p)
    lo, hi = p["trabajos"]["imprevistos_por_nivel"][i]
    cantidad = _elegir(rng, list(range(lo, hi + 1)))
    tipos = list(p["imprevistos"]["tipos"])
    a, b = p["imprevistos"]["momento"]
    planes = [
        ImprevistoPlan(
            tipo=_elegir(rng, tipos),
            momento=a + rng.random() * (b - a),
            dado_riesgo=rng.random(),
            dado_herido=rng.random(),
        )
        for _ in range(cantidad)
    ]
    return Dados(
        duracion=rng.random(),
        exito=rng.random(),
        botin=rng.random(),
        objetos=tuple(rng.random() for _ in cola.tabla_objetos(nombre, p)),
        imprevistos=tuple(sorted(planes, key=lambda x: x.momento)),
    )


def motivo_no_disponible(j: Jugador, nombre: str, ahora: datetime, p: dict) -> str | None:
    """Por qué no se puede encolar el trabajo ahora, o None si se puede."""
    d = cola.datos(nombre, p)
    i = d["nivel"] - 1
    desbloqueo = p["trabajos"]["nivel_jugador_desbloqueo"][i]
    if j.nivel < desbloqueo:
        return f"se desbloquea en el nivel {desbloqueo}"
    if not cola.cumple_requisito(j, nombre, p):
        return f"hace falta: {d['requiere']}"
    if cola.miembros_necesarios(nombre, p) > cola.tamano_banda(j):
        return f"hacen falta {cola.miembros_necesarios(nombre, p)} miembros en la banda"
    if d.get("contextual"):
        if any(t.nombre == nombre for t in j.trabajos):
            return "ya está en marcha o en la cola"
        disponible = j.esperas.get(nombre)
        if disponible is not None and disponible > ahora:
            return f"disponible desde {disponible:%d/%m %H:%M}"
    return None


def disponibles(j: Jugador, ahora: datetime, *, params: dict | None = None) -> list[str]:
    """Trabajos que se pueden encolar ahora (sin contar el lugar en la cola)."""
    p = params or cargar()
    return [n for n in p["trabajos"]["catalogo"] if motivo_no_disponible(j, n, ahora, p) is None]


def encolar(
    j: Jugador, nombre: str, ahora: datetime, rng: random.Random, *, params: dict | None = None
) -> Jugador:
    """Suma un trabajo a la cola; arranca solo si hay miembros y energía."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    motivo = motivo_no_disponible(j, nombre, ahora, p)
    if motivo is not None:
        raise AccionInvalida(motivo)
    if len(cola.en_cola(j)) >= cola.lugares_cola(j, p):
        raise AccionInvalida("la cola está llena")
    tr = Trabajo(id=j.proximo_id, nombre=nombre, dados=tirar_dados(nombre, rng, p))
    j = replace(j, trabajos=j.trabajos + (tr,), proximo_id=j.proximo_id + 1)
    return avanzar(j, ahora, params=p)  # arranca ya si puede


def fijar_reserva_energia(
    j: Jugador, reserva: float, ahora: datetime, *, params: dict | None = None
) -> Jugador:
    """Ajuste «Reserva de energía»: la cola no arranca un trabajo que deje la energía por debajo.

    Por defecto es 0. Sirve para juntar la energía de una mejora sin vaciar la cola.
    """
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if not 0 <= reserva <= progresion.energia_maxima(j, p):
        raise AccionInvalida("la reserva tiene que estar entre 0 y el máximo de energía")
    return avanzar(replace(j, reserva_energia=float(reserva)), ahora, params=p)  # bajarla destraba


def abortar(j: Jugador, trabajo_id: int, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Saca un trabajo de la cola o hace volver a la banda. La energía no se devuelve."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    tr = cola.buscar(j, trabajo_id)
    if tr.inicio is None:
        j = replace(j, trabajos=tuple(x for x in j.trabajos if x.id != trabajo_id))
    else:
        j = cola.terminar(j, tr, ahora, p, cancelado=True)
    return avanzar(j, ahora, params=p)


@dataclass(frozen=True)
class ImprevistoVisible:
    """Lo que el jugador ve de un imprevisto: nunca los dados."""

    trabajo_id: int
    tipo: str
    aparicion: datetime
    vence: datetime
    opciones: tuple[str, ...]
    objeto_bloqueado: bool  # «hay otra salida, pero te falta algo»


def imprevistos_visibles(
    j: Jugador, ahora: datetime, *, params: dict | None = None
) -> list[ImprevistoVisible]:
    """Imprevistos que saltaron y esperan respuesta. `j` tiene que estar avanzado a `ahora`."""
    p = params or cargar()
    visibles = []
    for tr in cola.en_curso(j):
        pendiente = cola.imprevisto_pendiente(tr, p)
        if pendiente is None or pendiente[1] > ahora:
            continue
        plan, aparicion, vence = pendiente
        opciones = ["arriesgada", "segura"]
        if cola.puede_usar_objeto(j, tr, plan.tipo, p):
            opciones.append("objeto")
        bloqueado = not cola.conoce_objeto(j, tr, plan.tipo, p)
        visibles.append(
            ImprevistoVisible(tr.id, plan.tipo, aparicion, vence, tuple(opciones), bloqueado)
        )
    return visibles


def responder(
    j: Jugador, trabajo_id: int, opcion: str, ahora: datetime, *, params: dict | None = None
) -> Jugador:
    """Contesta el imprevisto de un trabajo: arriesgada, segura u objeto."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    visibles = {v.trabajo_id: v for v in imprevistos_visibles(j, ahora, params=p)}
    if trabajo_id not in visibles:
        raise AccionInvalida("ese trabajo no tiene un imprevisto esperando respuesta")
    if opcion not in visibles[trabajo_id].opciones:
        raise AccionInvalida(f"la opción «{opcion}» no está disponible")
    j = cola.resolver(j, trabajo_id, opcion, ahora, p)
    return avanzar(j, ahora, params=p)
