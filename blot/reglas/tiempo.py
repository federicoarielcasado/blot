"""Avanzar el reloj de un jugador, evento por evento.

Entre dos eventos todo cambia de forma continua y exacta (`produccion`). Los
eventos (terminar un trabajo, vencer un imprevisto, alcanzar la energía para
arrancar el siguiente, pagar un guardia, curarse un secuaz) se procesan en
orden cronológico, porque uno puede afectar al otro: el botín de un trabajo
puede pagar el sueldo de un guardia.
"""

from __future__ import annotations

from datetime import datetime

from blot.reglas import cola, produccion
from blot.reglas.estado import Jugador
from blot.reglas.parametros import cargar

_MAX_EVENTOS = 1_000_000  # una temporada entera tiene unos miles; más es un error


def proximo_evento(j: Jugador, p: dict) -> datetime | None:
    candidatos = [produccion.proximo_pago_guardia(j), cola.proximo_evento(j, p)]
    candidatos = [c for c in candidatos if c is not None]
    if not candidatos:
        return None
    return max(min(candidatos), j.actualizado)


def avanzar(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Lleva el estado hasta `ahora`.

    Avanzar de una vez o en varios pasos da el mismo resultado: entrar más
    seguido no produce más.
    """
    p = params or cargar()
    if ahora < j.actualizado:
        # Unos segundos de diferencia son normales en el servidor: el pedido tomó la hora
        # al llegar y otro, más nuevo, guardó al jugador mientras este esperaba su turno.
        # Más que eso es un error (una zona horaria mal puesta, por ejemplo).
        if (j.actualizado - ahora).total_seconds() <= p["temporada"]["margen_reloj_s"]:
            return j
        raise ValueError("no se puede avanzar hacia atrás en el tiempo")
    for _ in range(_MAX_EVENTOS):
        t = proximo_evento(j, p)
        if t is None or t > ahora:
            return produccion.continuo(j, ahora, p)
        j = produccion.continuo(j, t, p)
        j = produccion.pagar_guardias(j, t, p)
        j = cola.aplicar_eventos(j, t, p)
    raise RuntimeError("demasiados eventos: revisar tiempo.avanzar")
