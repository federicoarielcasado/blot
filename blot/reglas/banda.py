"""Banda: contratar secuaces.

Los candidatos diarios, los retratos y el médico llegan con la pantalla de
banda; para trabajar alcanza con contratar.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from blot.reglas.economia import pagar
from blot.reglas.estado import AccionInvalida, Jugador, Secuaz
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
