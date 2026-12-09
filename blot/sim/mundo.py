"""Mundo compartido: varios perfiles en el mismo servidor, que se atacan entre sí.

Las sesiones de todos se ejecutan en orden cronológico. Como `avanzar` da lo
mismo en un paso que en varios, un jugador que recibe un ataque se puede
llevar al momento del ataque sin cambiar su temporada.

La política de pelea es simple y se puede leer de un vistazo: en cada sesión,
después de invertir y lavar (lo lavado está a salvo), busca el blanco que más
rinde por encima de lo que daría la misma energía en trabajos y lo ataca si
la probabilidad de ganar lo justifica. Las constantes de política no son
reglas del juego: describen cómo juega el perfil, como sus horarios.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial

from blot.reglas.combate import (
    botin_posible,
    cerrar,
    es_novato,
    iniciar,
    jugar_ronda,
    miembros_en_casa,
    motivo_no_puede_atacar,
    poder_banda,
    poder_guardia,
    probabilidad_victoria,
    programar_defensa,
)
from blot.reglas.estado import TIPOS_NEGOCIO, Jugador, ReglaDefensa, nuevo_jugador
from blot.reglas.mercado import comprar
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar
from blot.sim.simulacion import (
    DIA,
    INICIO,
    Perfil,
    Resultado,
    cerrar_dia,
    energia_reservada,
    horas_del_dia,
    perfiles,
    reserva,
    sesion,
    terminar,
)

# Un servidor de prueba como el del diseño: unos 15 testers y 20 rivales de la IA.
MEZCLA = {"intensivo": 3, "casual": 8, "casual_1": 4, "ia": 20}

# Política de pelea (no son reglas del juego).
PROBABILIDAD_MINIMA = 0.60   # no ataca por debajo de esto
PLATA_POR_ENERGIA = 50       # lo que rinde la energía en trabajos de nivel 2 (≈ $750 / 15)
ATAQUES_POR_SESION = 3
RESERVA_OBJETOS = {"venda": 2, "bomba_humo": 1}
DEFENSA = (
    ReglaDefensa("salud_bajo_50", "venda"),
    ReglaDefensa("en_negocio", "llamar_banda"),
)


@dataclass
class Habitante:
    id: str
    perfil: Perfil
    rng: random.Random
    res: Resultado


@dataclass(frozen=True)
class Combate:
    cuando: datetime
    atacante: str
    defensor: str
    perfil_atacante: str
    perfil_defensor: str
    tipo: str              # "ataque" o "golpe"
    negocio: str | None
    probabilidad: float    # la que vio el atacante al elegir
    final: str
    botin: int             # del defensor al atacante (negativo si perdió el atacante)
    nivel_atacante: int
    nivel_defensor: int
    rondas: int


@dataclass
class Mundo:
    jugadores: dict[str, Jugador]
    habitantes: dict[str, Habitante]
    rng: random.Random
    combates: list[Combate] = field(default_factory=list)
    tope_diario: int | None = None  # experimento: peleas por atacante por día (no es regla)

    def peleas_hoy(self, id_: str, ahora: datetime) -> int:
        dia = ahora.date()
        return sum(1 for c in self.combates if c.atacante == id_ and c.cuando.date() == dia)


# --- Elegir el blanco ----------------------------------------------------


def probabilidad(atacante: Jugador, defensor: Jugador, ahora: datetime, negocio: str | None,
                 p: dict) -> tuple[float, str]:
    """La mejor probabilidad que ve el atacante y con qué enfoque.

    No cuenta lo que no se ve: las reglas de defensa del rival (llamar a la
    banda, resguardar la caja).
    """
    if negocio is None:
        defensa = poder_banda(defensor, miembros_en_casa(defensor, ahora), None, p)
    else:
        n = defensor.negocio(negocio)
        if not n.defendido(ahora):
            return 1.0, "frontal"
        defensa = poder_guardia(n, p)
    miembros = miembros_en_casa(atacante, ahora)
    return max(
        (probabilidad_victoria(poder_banda(atacante, miembros, e, p), defensa, params=p), e)
        for e in p["combate"]["enfoques"]
    )


def blancos(m: Mundo, j: Jugador, ahora: datetime, p: dict) -> list[tuple]:
    """(valor, id, negocio, probabilidad, enfoque) de los blancos que convienen, del mejor al peor.

    valor = lo que se espera ganar − lo que se espera perder − lo que daría la
    misma energía en trabajos.
    """
    c = p["combate"]
    novato = es_novato(j, ahora, p)
    perdida = math.floor(j.sucio * p["pvp"]["botin_efectivo_sucio"])
    opciones = []
    for id_, d in m.jugadores.items():
        if id_ == j.id or (novato and not d.es_ia):
            continue  # el novato no ataca jugadores: perdería la protección
        d = avanzar(d, ahora, params=p)
        m.jugadores[id_] = d
        for negocio in (None, *(t for t in TIPOS_NEGOCIO if d.negocio(t) is not None)):
            if motivo_no_puede_atacar(j, d, ahora, negocio, p) is not None:
                continue
            botin = botin_posible(j, d, ahora, negocio, params=p)
            if botin <= 0:
                continue
            prob, enfoque = probabilidad(j, d, ahora, negocio, p)
            if prob < PROBABILIDAD_MINIMA:
                continue
            energia = c["energia_golpe"] if negocio else c["energia_ataque"]
            valor = prob * botin - (1 - prob) * perdida - energia * PLATA_POR_ENERGIA
            if valor > 0:
                opciones.append((valor, id_, negocio, prob, enfoque))
    return sorted(opciones, key=lambda o: (-o[0], o[1], o[2] or ""))


# --- La pelea ------------------------------------------------------------


def pelear(pelea, rng: random.Random, p: dict):
    """Juega las rondas: venda con la salud baja, adrenalina de entrada, escapar si va a perder."""
    danio = p["combate"]["danio_ronda"]
    mitad = p["salud"]["maximo"] / 2
    for _ in range(200):
        if pelea.final is not None:
            return pelea
        atk, de = pelea.atacante, pelea.defensor
        objetos = atk.objetos
        if atk.salud <= danio and probabilidad_victoria(atk.poder, de.poder, params=p) < 0.5:
            humo = "bomba_humo" if objetos.get("bomba_humo", 0) > 0 else None
            pelea = jugar_ronda(pelea, "escapar", rng, objeto=humo, params=p)
        elif atk.salud <= mitad and objetos.get("venda", 0) > 0:
            pelea = jugar_ronda(pelea, "atacar", rng, objeto="venda", params=p)
        elif not pelea.rondas and objetos.get("adrenalina", 0) > 0:
            pelea = jugar_ronda(pelea, "atacar", rng, objeto="adrenalina", params=p)
        else:
            pelea = jugar_ronda(pelea, "atacar", rng, params=p)
    raise AssertionError("una pelea no terminó en 200 rondas")


def _reponer(j: Jugador, ahora: datetime, perfil: Perfil, p: dict) -> Jugador:
    """Vendas y bomba de humo en la farmacia, con el limpio que no hace falta para mejorar."""
    precios = p["mercado"]["farmacia"]["precios"]
    for objeto, meta in RESERVA_OBJETOS.items():
        falta = meta - j.inventario.get(objeto, 0)
        if falta > 0 and j.limpio - precios[objeto] * falta >= reserva(j, perfil, "limpio", p):
            j = comprar(j, objeto, ahora, cantidad=falta, params=p)
    return j


def atacar(m: Mundo, hab: Habitante, j: Jugador, ahora: datetime, *, p: dict) -> Jugador:
    """El paso de PvP de una sesión."""
    j = _reponer(j, ahora, hab.perfil, p)
    c = p["combate"]
    for _ in range(ATAQUES_POR_SESION):
        if m.tope_diario is not None and m.peleas_hoy(j.id, ahora) >= m.tope_diario:
            break
        guardar = energia_reservada(j, hab.perfil, p)
        opciones = [
            o for o in blancos(m, j, ahora, p)
            if j.energia - (c["energia_golpe"] if o[2] else c["energia_ataque"]) >= guardar
        ]
        if not opciones:
            break
        _, id_, negocio, prob, enfoque = opciones[0]
        d = m.jugadores[id_]
        nivel_atk, nivel_def = j.nivel, d.nivel
        j, d, pelea = iniciar(j, d, ahora, enfoque=enfoque, negocio=negocio, params=p)
        pelea = pelear(pelea, m.rng, p)
        j, d, r = cerrar(j, d, pelea, ahora, m.rng, params=p)
        m.jugadores[id_] = d
        m.combates.append(Combate(
            ahora, j.id, id_, hab.perfil.nombre, m.habitantes[id_].perfil.nombre, pelea.tipo,
            negocio, prob, r.final, r.botin, nivel_atk, nivel_def, len(pelea.rondas),
        ))
    return j


# --- Temporada -----------------------------------------------------------


def simular_mundo(mezcla: dict[str, int] | None = None, *, dias: int | None = None,
                  semilla: int = 0, params: dict | None = None, pvp: bool = True,
                  tope_diario: int | None = None) -> Mundo:
    """Una temporada con todos los perfiles en el mismo servidor.

    Con `pvp=False` conviven sin atacarse (sirve de comparación). `tope_diario`
    limita las peleas que cada uno inicia por día: es un experimento para
    decidir si hace falta esa regla, no una regla del juego.
    """
    p = params or cargar()
    dias = dias or p["temporada"]["dias"]
    mezcla = mezcla or MEZCLA
    rng = random.Random(semilla)
    apertura = INICIO + timedelta(hours=p["temporada"]["horario_servidor"][0])
    catalogo = perfiles(p)
    m = Mundo({}, {}, random.Random(rng.randrange(2**32)), tope_diario=tope_diario)
    for nombre, cantidad in mezcla.items():
        perfil = catalogo[nombre]
        for k in range(1, cantidad + 1):
            id_ = f"{nombre}_{k}"
            j = nuevo_jugador(apertura, id=id_, es_ia=perfil.es_ia, params=p)
            m.jugadores[id_] = programar_defensa(j, list(DEFENSA), params=p)
            m.habitantes[id_] = Habitante(id_, perfil, random.Random(rng.randrange(2**32)),
                                          Resultado(nombre))
    orden = {id_: i for i, id_ in enumerate(m.habitantes)}
    for dia in range(1, dias + 1):
        base = INICIO + (dia - 1) * DIA
        agenda = sorted(
            (base + timedelta(hours=h), orden[id_], id_)
            for id_, hab in m.habitantes.items()
            for h in horas_del_dia(hab.perfil, hab.rng, p)
        )
        for ahora, _, id_ in agenda:
            hab, j = m.habitantes[id_], m.jugadores[id_]
            if ahora < j.actualizado:
                continue
            gancho = partial(atacar, m, hab, p=p) if pvp else None
            m.jugadores[id_] = sesion(j, ahora, hab.rng, hab.perfil, p, hab.res.mejoras, gancho)
        for id_, hab in m.habitantes.items():
            m.jugadores[id_] = cerrar_dia(m.jugadores[id_], dia, hab.perfil, hab.res, p)
    for id_, hab in m.habitantes.items():
        terminar(m.jugadores[id_], hab.res, p)
    return m
