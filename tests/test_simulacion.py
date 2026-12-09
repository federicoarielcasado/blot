from datetime import timedelta

from blot.reglas.parametros import cargar
from blot.sim.simulacion import INICIO, con_cambios, perfiles, simular
from conftest import iguales

P = cargar()


def test_misma_semilla_misma_temporada():
    perfil = perfiles(P)["ia"]
    a = simular(perfil, dias=3, semilla=4, params=P)
    b = simular(perfil, dias=3, semilla=4, params=P)
    assert a.dias == b.dias
    iguales(a.final, b.final)


def test_el_casual_arma_la_cadena_y_trabaja():
    r = simular(perfiles(P)["casual"], dias=3, params=P)
    final = r.final
    assert final.punto_de_venta is not None and final.lavadero is not None
    assert final.secuaces
    assert r.dias[-1]["trabajos_ok"] > 0
    assert [d["dia"] for d in r.dias] == [1, 2, 3]
    assert r.dias[-1]["patrimonio"] > r.dias[0]["patrimonio"]


def test_inversion_no_trabaja():
    r = simular(perfiles(P)["inversion"], dias=2, params=P)
    assert r.dias[-1]["trabajos_ok"] == 0 and r.final.respeto > 0  # el respeto sale de mejorar


def test_con_cambios_no_toca_los_parametros_originales():
    q = con_cambios(P, {"trabajos.lugares_cola": 8})
    assert q["trabajos"]["lugares_cola"] == 8
    assert P["trabajos"]["lugares_cola"] == 3


def test_hueco_sin_compras_pendientes():
    r = simular(perfiles(P)["casual"], dias=2, params=P)
    inicio = INICIO + timedelta(hours=10)
    r.mejoras = [inicio + timedelta(days=1)]
    r.agotado = False
    assert r.hueco_maximo(inicio, inicio + timedelta(days=4)) == 3
    r.agotado = True  # compró todo: el tramo final no cuenta
    assert r.hueco_maximo(inicio, inicio + timedelta(days=4)) == 1
