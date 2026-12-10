"""El calendario de la temporada: hora local, días, horario del servidor y cierre."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone


def zona(p: dict) -> timezone:
    return timezone(timedelta(hours=p["temporada"]["zona_horaria"]))


def hora_local(ahora: datetime, p: dict) -> datetime:
    return ahora.astimezone(zona(p))


def fecha_local(ahora: datetime, p: dict) -> date:
    """El día del calendario del servidor: los candidatos y los avisos cambian con él."""
    return hora_local(ahora, p).date()
