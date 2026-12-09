from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas.economia import avanzar, mejorar
from blot.reglas.estado import nuevo_jugador
from blot.reglas.parametros import cargar
from blot.reglas.progresion import (
    energia_maxima,
    respeto_acumulado,
    respeto_para_nivel,
    sumar_respeto,
)

T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
H = timedelta(hours=1)
P = cargar()


def test_curva_de_respeto():
    nv = P["nivel"]
    assert respeto_para_nivel(2, P) == round(nv["respeto_base"] * 2 ** nv["exponente"])
    assert respeto_acumulado(1, P) == 0
    assert respeto_acumulado(3, P) == respeto_para_nivel(2, P) + respeto_para_nivel(3, P)


def test_sumar_respeto_sube_varios_niveles():
    j = sumar_respeto(nuevo_jugador(T0), respeto_acumulado(4, P), P)
    assert j.nivel == 4
    j = sumar_respeto(j, respeto_para_nivel(5, P) - 1, P)
    assert j.nivel == 4
    assert sumar_respeto(j, 1, P).nivel == 5


def test_nivel_maximo():
    j = sumar_respeto(nuevo_jugador(T0), 10**12, P)
    assert j.nivel == P["nivel"]["maximo"]


def test_subir_de_nivel_aumenta_el_maximo_pero_no_recarga():
    j = replace(nuevo_jugador(T0), energia=50.0)
    j = sumar_respeto(j, respeto_acumulado(5, P), P)
    assert energia_maxima(j, P) == 100 + 2 * 4
    assert j.energia == 50


def test_el_tiempo_de_llenado_no_cambia_con_el_nivel():
    j = replace(sumar_respeto(nuevo_jugador(T0), respeto_acumulado(11, P), P), energia=0.0)
    assert avanzar(j, T0 + 14 * H).energia == pytest.approx(120 / 2)
    assert avanzar(j, T0 + 28 * H).energia == pytest.approx(120)


def test_mejorar_da_respeto():
    j = mejorar(nuevo_jugador(T0), "deposito", T0)
    assert j.respeto == P["respeto"]["mejora"]
