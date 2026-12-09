"""Banda: contratar secuaces y elegir qué arma lleva cada uno.

Los candidatos diarios, los retratos y el médico llegan con la pantalla de
banda; para trabajar y pelear alcanza con esto.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from blot.reglas.economia import pagar
from blot.reglas.estado import JEFE, TIPOS_NEGOCIO, AccionInvalida, Jugador, Secuaz
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar


def lugares(j: Jugador, params: dict) -> int:
    """Lugares para secuaces que da el cuartel."""
    return params["cuartel"]["lugares_secuaces"][j.cuartel - 1]


def contratar_secuaz(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Suma un secuaz con un pago único en sucio."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if len(j.secuaces) >= lugares(j, p):
        raise AccionInvalida("no hay lugar en el cuartel")
    j = pagar(j, p["secuaces"]["costo_contratacion"], "sucio", 0)
    nuevo = Secuaz(id=max((s.id for s in j.secuaces), default=0) + 1)
    j = replace(j, secuaces=j.secuaces + (nuevo,))
    return avanzar(j, ahora, params=p)  # puede destrabar un trabajo de la cola


def armas_en_uso(j: Jugador, arma: str) -> int:
    """Cuántas unidades del arma están en manos de la banda o de los guardias."""
    en_banda = sum(1 for a in j.equipo.values() if a == arma)
    en_guardias = sum(
        1 for t in TIPOS_NEGOCIO if (n := j.negocio(t)) is not None and n.guardia_arma == arma
    )
    return en_banda + en_guardias


def _validar_arma(j: Jugador, arma: str, en_uso_actual: str | None, p: dict) -> None:
    if arma not in p["armas"]["catalogo"]:
        raise AccionInvalida(f"«{arma}» no es un arma")
    libres = j.inventario.get(arma, 0) - armas_en_uso(j, arma) + (1 if en_uso_actual == arma else 0)
    if libres <= 0:
        raise AccionInvalida(f"no tenés una {arma} libre")


def equipar(
    j: Jugador, miembro: int, arma: str | None, ahora: datetime, *, params: dict | None = None
) -> Jugador:
    """Le da un arma a un miembro (None para dejarlo sin arma). Nada se elige solo."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if miembro != JEFE and all(s.id != miembro for s in j.secuaces):
        raise AccionInvalida(f"no hay un miembro {miembro} en la banda")
    equipo = dict(j.equipo)
    if arma is None:
        equipo.pop(miembro, None)
    else:
        _validar_arma(j, arma, j.equipo.get(miembro), p)
        equipo[miembro] = arma
    return replace(j, equipo=equipo)


def armar_guardia(
    j: Jugador, tipo: str, arma: str | None, ahora: datetime, *, params: dict | None = None
) -> Jugador:
    """Le da un arma al guardia de un negocio (None para sacársela)."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    n = j.negocio(tipo)
    if n is None or not n.tiene_guardia:
        raise AccionInvalida(f"{tipo} no tiene guardia")
    if arma is not None:
        _validar_arma(j, arma, n.guardia_arma, p)
    return replace(j, **{tipo: replace(n, guardia_arma=arma)})
