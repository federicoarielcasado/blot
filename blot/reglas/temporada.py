"""El calendario de la temporada: hora local, días, horario del servidor y cierre.

La temporada de prueba dura 14 días. El día 7 llega el aviso de mitad de
temporada; el día 14 a las 22:00, al cierre del servidor, el ranking se
congela. El servidor abre de 10 a 22, pero la producción y la energía
siguen corriendo con él cerrado.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from blot.reglas import cola
from blot.reglas.economia import patrimonio
from blot.reglas.estado import Jugador
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar


def zona(p: dict) -> timezone:
    return timezone(timedelta(hours=p["temporada"]["zona_horaria"]))


def hora_local(ahora: datetime, p: dict) -> datetime:
    return ahora.astimezone(zona(p))


def fecha_local(ahora: datetime, p: dict) -> date:
    """El día del calendario del servidor: los candidatos y los avisos cambian con él."""
    return hora_local(ahora, p).date()


def dia(inicio: datetime, ahora: datetime, *, params: dict | None = None) -> int:
    """El día de la temporada, contando desde 1 el día de `inicio`."""
    p = params or cargar()
    return (fecha_local(ahora, p) - fecha_local(inicio, p)).days + 1


def fin(inicio: datetime, *, params: dict | None = None) -> datetime:
    """El último día, a la hora de cierre: ahí se congela el ranking."""
    p = params or cargar()
    t = p["temporada"]
    hora, minuto = (int(x) for x in t["cierre"].split(":"))
    ultimo = fecha_local(inicio, p) + timedelta(days=t["dias"] - 1)
    return datetime.combine(ultimo, time(hora, minuto), zona(p))


def servidor_abierto(ahora: datetime, *, params: dict | None = None) -> bool:
    """De 10 a 22, hora local."""
    p = params or cargar()
    abre, cierra = p["temporada"]["horario_servidor"]
    h = hora_local(ahora, p)
    return abre <= h.hour + h.minute / 60 < cierra


def estado(inicio: datetime, ahora: datetime, *, params: dict | None = None) -> str:
    """por_empezar, en_curso o cerrada."""
    p = params or cargar()
    if ahora < inicio:
        return "por_empezar"
    return "cerrada" if ahora >= fin(inicio, params=p) else "en_curso"


def toca_aviso_mitad(inicio: datetime, ahora: datetime, *, params: dict | None = None) -> bool:
    """Desde el día 7 y hasta el cierre. El servidor recuerda a quién ya se lo mostró."""
    p = params or cargar()
    return (estado(inicio, ahora, params=p) == "en_curso"
            and dia(inicio, ahora, params=p) >= p["temporada"]["aviso_dia"])


def resumen(j: Jugador, ahora: datetime, *, params: dict | None = None) -> dict:
    """El resumen personal del aviso de mitad y de la pantalla de cierre."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p) if j.actualizado <= ahora else j
    maestrias = {n: e for n in j.maestria if (e := cola.escalon(j, n, p)) > 0}
    return {
        "patrimonio": patrimonio(j, params=p),
        "poderio": round(j.poderio, 1),
        "nivel": j.nivel,
        "respeto": j.respeto,
        "peleas": dict(j.peleas),
        "maestrias": maestrias,  # trabajo → escalón (1 bronce, 2 plata, 3 oro)
    }
