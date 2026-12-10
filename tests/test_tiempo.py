from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas.estado import nuevo_jugador
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar

P = cargar()
T0 = datetime(2026, 12, 1, 13, tzinfo=timezone.utc)


def test_unos_segundos_hacia_atras_no_cambian_nada():
    """Un pedido que esperó su turno puede traer una hora un poco más vieja que el estado."""
    j = avanzar(nuevo_jugador(T0), T0 + timedelta(minutes=10), params=P)
    assert avanzar(j, T0 + timedelta(minutes=10, seconds=-5), params=P) is j


def test_mucho_hacia_atras_sigue_siendo_un_error():
    j = avanzar(nuevo_jugador(T0), T0 + timedelta(hours=3), params=P)
    with pytest.raises(ValueError, match="atrás"):
        avanzar(j, T0, params=P)
