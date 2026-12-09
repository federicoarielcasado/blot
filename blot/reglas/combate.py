"""Combate del MVP: pelea por rondas, defensa programada y golpes.

Implementado: la probabilidad de ganar un choque.
Pendiente (fase 0, paso 3): rondas, objetos, escape, defensa programada,
golpes a negocios y botín.
"""

from __future__ import annotations

from blot.reglas.parametros import cargar


def probabilidad_victoria(ataque: float, defensa: float, *, params: dict | None = None) -> float:
    """Probabilidad de que gane el atacante.

    P = A^k / (A^k + (v·D)^k), con v la ventaja del defensor,
    recortada entre el mínimo y el máximo de los parámetros.
    """
    c = (params or cargar())["combate"]
    k = c["k"]
    a = ataque**k
    d = (c["ventaja_defensor"] * defensa) ** k
    if a + d == 0:
        return 0.5
    p = a / (a + d)
    return min(max(p, c["probabilidad_min"]), c["probabilidad_max"])
