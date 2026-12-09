"""Mercado: el armero, la ferretería, la farmacia y el médico.

Cada puesto acepta un tipo de plata (el armero sucio; la ferretería y la
farmacia limpio; el médico cualquiera), lo que le da otro motivo al lavado.
Armas y herramientas se venden a la mitad de lo que costaron; los objetos de
imprevistos y la adrenalina no se venden ni se compran: salen como botín.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import datetime

from blot.reglas.banda import armas_en_uso
from blot.reglas.economia import pagar
from blot.reglas.estado import JEFE, TIPOS_NEGOCIO, AccionInvalida, Jugador
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar

MONEDAS = ("sucio", "limpio")


# --- Catálogo ------------------------------------------------------------


def puesto(articulo: str, p: dict) -> str | None:
    """En qué puesto se compra el artículo (None si no está a la venta)."""
    arma = p["armas"]["catalogo"].get(articulo)
    if arma is not None:
        return "armero" if "mejora_de" not in arma else None
    for nombre in ("ferreteria", "farmacia"):
        if articulo in p["mercado"][nombre]["precios"]:
            return nombre
    return None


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


def mejora_de_arma(arma: str, p: dict) -> str | None:
    """El arma de nivel 2 que sale de mejorar esta (None si no se mejora)."""
    return next(
        (n for n, d in p["armas"]["catalogo"].items() if d.get("mejora_de") == arma), None
    )


def se_vende(articulo: str, p: dict) -> bool:
    """Armas y herramientas sí; venda, bomba de humo y botín no."""
    return articulo in p["armas"]["catalogo"] or articulo in p["mercado"]["ferreteria"]["precios"]


def _moneda_venta(articulo: str, p: dict) -> str:
    """Se cobra en la plata del puesto donde se compra."""
    if articulo in p["armas"]["catalogo"]:
        return p["mercado"]["armero"]["moneda"]
    return p["mercado"]["ferreteria"]["moneda"]


def _sumar(j: Jugador, articulo: str, cantidad: int) -> Jugador:
    inventario = dict(j.inventario)
    inventario[articulo] = inventario.get(articulo, 0) + cantidad
    return replace(j, inventario=inventario)


# --- Comprar, mejorar y vender ------------------------------------------


def comprar(
    j: Jugador, articulo: str, ahora: datetime, *, cantidad: int = 1, params: dict | None = None
) -> Jugador:
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    donde = puesto(articulo, p)
    if donde is None:
        raise AccionInvalida(f"«{articulo}» no se vende en el Mercado")
    if cantidad < 1:
        raise AccionInvalida("la cantidad tiene que ser al menos 1")
    precio = p["armas"]["catalogo"][articulo]["precio"] if donde == "armero" else costo(articulo, p)
    j = pagar(j, precio * cantidad, p["mercado"][donde]["moneda"], 0)
    j = _sumar(j, articulo, cantidad)
    return avanzar(j, ahora, params=p)  # una herramienta o un arma puede destrabar la cola


def mejorar_arma(j: Jugador, arma: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Pasa una unidad del arma a nivel 2 en el armero. No se vuelve atrás.

    Si todas las unidades están en uso, mejora la que lleva alguien y esa
    persona se queda con la nueva.
    """
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    nueva = mejora_de_arma(arma, p)
    if nueva is None:
        raise AccionInvalida(f"«{arma}» no se puede mejorar")
    if j.inventario.get(arma, 0) < 1:
        raise AccionInvalida(f"no tenés {arma}")
    precio = p["armas"]["catalogo"][nueva]["precio"]
    j = pagar(j, precio, p["mercado"]["armero"]["moneda"], 0)
    if armas_en_uso(j, arma) >= j.inventario[arma]:
        j = _pasar_portador(j, arma, nueva)
    return _sumar(_sumar(j, arma, -1), nueva, 1)


def _pasar_portador(j: Jugador, arma: str, nueva: str) -> Jugador:
    """El primero que lleva `arma` (jefe, secuaces, guardias) pasa a llevar `nueva`."""
    for miembro in sorted(j.equipo, key=lambda m: (m != JEFE, m)):
        if j.equipo[miembro] == arma:
            return replace(j, equipo={**j.equipo, miembro: nueva})
    for tipo in TIPOS_NEGOCIO:
        n = j.negocio(tipo)
        if n is not None and n.guardia_arma == arma:
            return replace(j, **{tipo: replace(n, guardia_arma=nueva)})
    raise AssertionError("arma en uso sin portador")


def vender(
    j: Jugador, articulo: str, ahora: datetime, *, cantidad: int = 1, params: dict | None = None
) -> Jugador:
    """Vende armas o herramientas libres a la mitad de lo que costaron."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if not se_vende(articulo, p):
        raise AccionInvalida(f"«{articulo}» no se vende")
    libres = j.inventario.get(articulo, 0) - armas_en_uso(j, articulo)
    if cantidad < 1 or libres < cantidad:
        raise AccionInvalida(f"no tenés {cantidad} {articulo} sin usar")
    monto = math.floor(costo(articulo, p) * p["mercado"]["venta"]) * cantidad
    moneda = _moneda_venta(articulo, p)
    j = _sumar(j, articulo, -cantidad)
    return replace(j, **{moneda: getattr(j, moneda) + monto})


# --- Médico --------------------------------------------------------------


def precio_salud(j: Jugador, puntos: float, p: dict) -> int:
    m = p["mercado"]["medico"]
    return math.ceil(puntos * (m["salud_por_punto"] + m["salud_por_punto_nivel"] * j.nivel))


def precio_secuaz(j: Jugador, p: dict) -> int:
    m = p["mercado"]["medico"]
    return m["secuaz"] + m["secuaz_nivel"] * j.nivel


def _validar_moneda(moneda: str) -> None:
    if moneda not in MONEDAS:
        raise AccionInvalida(f"el médico cobra en sucio o limpio, no en «{moneda}»")


def curar(j: Jugador, moneda: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Llena la salud al instante. El precio sube con el nivel del jugador."""
    p = params or cargar()
    _validar_moneda(moneda)
    j = avanzar(j, ahora, params=p)
    faltan = p["salud"]["maximo"] - j.salud
    if faltan <= 0:
        raise AccionInvalida("la salud ya está llena")
    j = pagar(j, precio_salud(j, faltan, p), moneda, 0)
    return replace(j, salud=float(p["salud"]["maximo"]))


def curar_secuaz(
    j: Jugador, secuaz: int, moneda: str, ahora: datetime, *, params: dict | None = None
) -> Jugador:
    """Cura al instante a un secuaz herido; puede destrabar un trabajo de la cola."""
    p = params or cargar()
    _validar_moneda(moneda)
    j = avanzar(j, ahora, params=p)
    s = next((s for s in j.secuaces if s.id == secuaz), None)
    if s is None:
        raise AccionInvalida(f"no hay un secuaz {secuaz}")
    if not s.herido(ahora):
        raise AccionInvalida("ese secuaz no está herido")
    j = pagar(j, precio_secuaz(j, p), moneda, 0)
    secuaces = tuple(replace(x, herido_hasta=None) if x.id == secuaz else x for x in j.secuaces)
    return avanzar(replace(j, secuaces=secuaces), ahora, params=p)
