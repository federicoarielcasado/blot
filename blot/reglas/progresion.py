"""Respeto, nivel y energía máxima."""

from __future__ import annotations

import math
from dataclasses import replace

from blot.reglas.estado import Jugador


def respeto_para_nivel(n: int, params: dict) -> int:
    """Respeto para pasar del nivel n - 1 al n: R0 · n^p."""
    nv = params["nivel"]
    return round(nv["respeto_base"] * n ** nv["exponente"])


def respeto_acumulado(n: int, params: dict) -> int:
    """Respeto total que hace falta para estar en el nivel n."""
    return sum(respeto_para_nivel(k, params) for k in range(2, n + 1))


def sumar_respeto(j: Jugador, cantidad: float, params: dict) -> Jugador:
    """Suma respeto y sube los niveles que correspondan. No recarga las barras."""
    respeto = j.respeto + math.floor(cantidad)
    nivel = j.nivel
    maximo = params["nivel"]["maximo"]
    while nivel < maximo and respeto >= respeto_acumulado(nivel + 1, params):
        nivel += 1
    return replace(j, respeto=respeto, nivel=nivel)


def energia_maxima(j: Jugador, params: dict) -> float:
    e = params["energia"]
    return float(e["maximo_inicial"] + e["aumento_por_nivel"] * (j.nivel - 1))


def recarga_energia(j: Jugador, params: dict) -> float:
    """Energía por hora: el máximo dividido el tiempo de llenado, que no cambia con el nivel."""
    return energia_maxima(j, params) / params["energia"]["horas_llenado"]
