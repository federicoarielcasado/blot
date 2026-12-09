"""Precios del catálogo de armas y herramientas.

Solo lee parámetros: lo usan el Mercado (comprar y vender) y el patrimonio
(el equipo cuenta por lo que se recupera al venderlo).
"""

from __future__ import annotations

import math

from blot.reglas.estado import AccionInvalida, Jugador


def costo(articulo: str, p: dict) -> int:
    """Lo que costó en total: un arma de nivel 2 suma su base y la mejora."""
    arma = p["armas"]["catalogo"].get(articulo)
    if arma is not None:
        base = arma.get("mejora_de")
        return arma["precio"] + (costo(base, p) if base else 0)
    for nombre in ("ferreteria", "farmacia"):
        precios = p["mercado"][nombre]["precios"]
        if articulo in precios:
            return precios[articulo]
    raise AccionInvalida(f"«{articulo}» no tiene precio")


def se_vende(articulo: str, p: dict) -> bool:
    """Armas y herramientas sí; venda, bomba de humo y botín no."""
    return articulo in p["armas"]["catalogo"] or articulo in p["mercado"]["ferreteria"]["precios"]


def reventa(articulo: str, p: dict) -> int:
    """Lo que paga el Mercado por una unidad."""
    return math.floor(costo(articulo, p) * p["mercado"]["venta"])


def valor_equipo(j: Jugador, p: dict) -> int:
    """Lo que se recuperaría vendiendo todas las armas y herramientas."""
    return sum(reventa(a, p) * n for a, n in j.inventario.items() if n > 0 and se_vende(a, p))
