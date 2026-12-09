from datetime import timedelta

from blot.reglas.parametros import cargar
from blot.sim.mundo import simular_mundo
from blot.sim.simulacion import INICIO
from conftest import iguales

P = cargar()
CHICO = {"intensivo": 2, "casual": 2, "casual_1": 1, "ia": 4}


def test_mundo_deterministico():
    a = simular_mundo(CHICO, dias=3, semilla=7, params=P)
    b = simular_mundo(CHICO, dias=3, semilla=7, params=P)
    assert a.combates == b.combates
    for id_ in a.jugadores:
        iguales(a.jugadores[id_], b.jugadores[id_])


def test_sin_pvp_no_hay_peleas():
    m = simular_mundo(CHICO, dias=2, params=P, pvp=False)
    assert m.combates == []
    assert all(h.res.dias[-1]["trabajos_ok"] > 0 for h in m.habitantes.values())


def test_con_pvp_hay_peleas_y_se_respetan_los_novatos():
    m = simular_mundo(dias=5, semilla=1, params=P)  # el mundo completo: con guardias, hay pocas
    assert m.combates
    apertura = INICIO + timedelta(hours=P["temporada"]["horario_servidor"][0])
    fin_novato = apertura + timedelta(hours=P["pvp"]["novato_horas"])
    for c in m.combates:
        humano = c.perfil_defensor != "ia"
        if humano and c.cuando < fin_novato:
            assert c.nivel_defensor >= P["pvp"]["novato_nivel"]
        assert c.probabilidad >= 0.6 and c.final in ("gana_atacante", "gana_defensor", "escape", "humo")


def test_el_botin_va_hacia_el_que_gana():
    m = simular_mundo(CHICO, dias=3, semilla=2, params=P)
    for c in m.combates:
        if c.final == "gana_atacante":
            assert c.botin >= 0
        elif c.final == "gana_defensor":
            assert c.botin <= 0
        elif c.final == "escape":
            assert c.botin == 0


def test_tope_diario_limita_las_peleas():
    m = simular_mundo(CHICO, dias=3, semilla=1, params=P, tope_diario=1)
    por_dia: dict[tuple[str, object], int] = {}
    for c in m.combates:
        clave = (c.atacante, c.cuando.date())
        por_dia[clave] = por_dia.get(clave, 0) + 1
    assert max(por_dia.values(), default=0) <= 1
