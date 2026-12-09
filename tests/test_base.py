import pytest

from blot.reglas.combate import probabilidad_victoria
from blot.reglas.parametros import cargar


def test_parametros_cargan():
    p = cargar()
    assert p["temporada"]["dias"] == 14
    assert p["economia"]["precio_caja"] == 40


@pytest.mark.parametrize(
    "ventaja, esperado",
    [(1.2, 0.59), (1.5, 0.69), (2, 0.80), (3, 0.90)],
)
def test_tabla_del_documento_sin_ventaja_defensor(ventaja, esperado):
    params = cargar()
    params = {**params, "combate": {**params["combate"], "ventaja_defensor": 1.0}}
    assert probabilidad_victoria(ventaja, 1, params=params) == pytest.approx(esperado, abs=0.01)


def test_limites():
    assert probabilidad_victoria(100, 1) == 0.95
    assert probabilidad_victoria(1, 100) == 0.05
