"""Economía del MVP: cobro, lavado, mejoras, guardias y patrimonio.

Todas las acciones empiezan llamando a `avanzar`, que lleva el estado hasta
`ahora`, y recién después aplican lo suyo. Así una mejora nunca cambia la
producción de las horas que ya pasaron. Lo que corre solo entre acciones
(producción, lavado, barras) está en `produccion.py`.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import datetime

from blot.reglas.catalogo import valor_equipo
from blot.reglas.estado import TIPOS_NEGOCIO, AccionInvalida, Jugador, Negocio
from blot.reglas.parametros import cargar
from blot.reglas.produccion import DIA, HORAS_DIA, capacidad_lavadero
from blot.reglas.progresion import sumar_respeto
from blot.reglas.tiempo import avanzar

__all__ = [
    "abrir",
    "avanzar",
    "carga_disponible",
    "cobrar",
    "lavar",
    "mejorar",
    "mejorar_cuartel",
    "patrimonio",
    "poner_guardia",
    "sacar_guardia",
]

_EPS_PESOS = 1e-6  # para que 2879.9999999 cuente como 2880 al cobrar


def nivel_maximo_negocio(params: dict) -> int:
    return len(params["mejoras"]) + 1


def carga_disponible(j: Jugador, *, params: dict | None = None) -> int:
    """Cuánto sucio más acepta el lavadero ahora (0 si no hay lavadero)."""
    p = params or cargar()
    lav = j.lavadero
    if lav is None:
        return 0
    tope = capacidad_lavadero(lav.nivel, p) * p["economia"]["horas_carga_lavadero"] / HORAS_DIA
    return max(0, math.floor(tope - lav.stock + _EPS_PESOS))


# --- Acciones ------------------------------------------------------------


def cobrar(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Cobra la caja del punto de venta (sucio) y la del lavadero (limpio).

    Se cobran pesos enteros; la fracción queda en la caja para la próxima.
    """
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    cambios: dict = {}
    if j.punto_de_venta is not None:
        pesos = math.floor(j.punto_de_venta.caja + _EPS_PESOS)
        cambios["sucio"] = j.sucio + pesos
        cambios["punto_de_venta"] = replace(
            j.punto_de_venta, caja=max(0.0, j.punto_de_venta.caja - pesos)
        )
    if j.lavadero is not None:
        pesos = math.floor(j.lavadero.caja + _EPS_PESOS)
        cambios["limpio"] = j.limpio + pesos
        cambios["lavadero"] = replace(j.lavadero, caja=max(0.0, j.lavadero.caja - pesos))
    return replace(j, **cambios)


def lavar(j: Jugador, monto: int, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Carga efectivo sucio en el lavadero, que lo lava de a poco (ver `avanzar`)."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if j.lavadero is None:
        raise AccionInvalida("no tenés lavadero")
    if monto <= 0:
        raise AccionInvalida("el monto a lavar tiene que ser positivo")
    if monto > j.sucio:
        raise AccionInvalida(f"no tenés ${monto} sucios")
    disponible = carga_disponible(j, params=p)
    if monto > disponible:
        raise AccionInvalida(f"el lavadero acepta hasta ${disponible} más")
    lav = replace(j.lavadero, stock=j.lavadero.stock + monto)
    return replace(j, sucio=j.sucio - monto, lavadero=lav)


def pagar(j: Jugador, dinero: int, moneda: str, energia: float) -> Jugador:
    """Descuenta un costo o levanta AccionInvalida si no alcanza."""
    if moneda not in ("sucio", "limpio"):
        raise ValueError(f"moneda desconocida: {moneda}")
    if getattr(j, moneda) < dinero:
        raise AccionInvalida(f"hacen falta ${dinero} {moneda}s")
    if j.energia < energia:
        raise AccionInvalida(f"hacen falta {energia} de energía")
    return replace(j, **{moneda: getattr(j, moneda) - dinero}, energia=j.energia - energia)


def abrir(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Abre un negocio en nivel 1. El depósito viene incluido."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if j.negocio(tipo) is not None:
        raise AccionInvalida(f"ya tenés {tipo}")
    datos = p["negocios"][tipo]
    costo = datos["costo_apertura"]
    j = pagar(j, costo, datos["moneda_apertura"], 0)
    j = replace(j, **{tipo: Negocio(nivel=1, invertido=costo)})
    return sumar_respeto(j, p["respeto"]["abrir_negocio"], p)


def mejorar(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Sube un negocio un nivel, pagando dinero y energía."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    n = j.negocio(tipo)
    if n is None:
        raise AccionInvalida(f"no tenés {tipo}")
    if n.nivel >= nivel_maximo_negocio(p):
        raise AccionInvalida(f"{tipo} ya está en el nivel máximo")
    mejora = next(m for m in p["mejoras"] if m["nivel"] == n.nivel + 1)
    j = pagar(j, mejora["dinero"], mejora["moneda"], mejora["energia"])
    n = replace(n, nivel=n.nivel + 1, invertido=n.invertido + mejora["dinero"])
    return sumar_respeto(replace(j, **{tipo: n}), p["respeto"]["mejora"], p)


def mejorar_cuartel(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Sube el cuartel un nivel (más lugares para secuaces)."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    c = p["cuartel"]
    if j.cuartel >= c["niveles"]:
        raise AccionInvalida("el cuartel ya está en el nivel máximo")
    i = j.cuartel - 1
    j = pagar(j, c["costo_mejora"][i], c["moneda_mejora"], c["energia_mejora"][i])
    return sumar_respeto(replace(j, cuartel=j.cuartel + 1), p["respeto"]["mejora"], p)


def poner_guardia(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Contrata un guardia para el negocio; paga el primer día en el momento."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    n = j.negocio(tipo)
    if n is None:
        raise AccionInvalida(f"no tenés {tipo}")
    if n.tiene_guardia:
        raise AccionInvalida(f"{tipo} ya tiene guardia")
    j = pagar(j, p["guardia"]["costo_diario"], "sucio", 0)
    return replace(j, **{tipo: replace(n, guardia_hasta=ahora + DIA)})


def sacar_guardia(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Despide al guardia. Lo ya pagado no se devuelve."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    n = j.negocio(tipo)
    if n is None or not n.tiene_guardia:
        raise AccionInvalida(f"{tipo} no tiene guardia")
    return replace(j, **{tipo: replace(n, guardia_hasta=None)})


# --- Ranking -------------------------------------------------------------


def patrimonio(j: Jugador, *, params: dict | None = None) -> int:
    """Limpio + invertido en negocios y cuartel + reventa del equipo + la mitad del sucio.

    El sucio pesa la mitad porque está en riesgo. El equipo (armas y
    herramientas) cuenta por lo que paga el Mercado al venderlo: equiparse no
    resta.

    Lo cargado en el lavadero sigue siendo sucio y lo lavado sin retirar ya es
    limpio: así cargar el lavadero no baja el patrimonio. La caja del punto de
    venta sin cobrar no cuenta: premia cobrar.
    """
    p = params or cargar()
    peso = p["ranking"]["peso_sucio_patrimonio"]
    negocios = [n for t in TIPOS_NEGOCIO if (n := j.negocio(t)) is not None]
    invertido = sum(n.invertido for n in negocios) + invertido_cuartel(j, p)
    limpio = j.limpio
    sucio = float(j.sucio)
    if j.lavadero is not None:
        limpio += j.lavadero.caja
        sucio += j.lavadero.stock
    return math.floor(limpio + invertido + valor_equipo(j, p) + peso * sucio + _EPS_PESOS)


def invertido_cuartel(j: Jugador, p: dict) -> int:
    """Lo pagado en mejoras del cuartel (el nivel 1 viene incluido)."""
    return sum(p["cuartel"]["costo_mejora"][: j.cuartel - 1])
