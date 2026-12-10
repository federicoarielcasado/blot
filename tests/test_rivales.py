import random
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from blot.reglas.estado import Negocio, Secuaz, nuevo_jugador
from blot.reglas.parametros import cargar
from blot.reglas.rivales import (
    franja_salud,
    hora_de_sugeridos,
    rango_probabilidad,
    sugeridos,
    ver_rival,
)

P = cargar()
T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
H = timedelta(hours=1)


def jugador(id, nivel=6, **kw):
    j = nuevo_jugador(T0 - 72 * H, id=id, params=P)
    return replace(j, nivel=nivel, protegido=False, **kw)


def test_rango_de_probabilidad_en_tramos():
    assert rango_probabilidad(0.66, P) == (0.60, 0.75)
    assert rango_probabilidad(0.0, P) == (0.0, 0.15)
    assert rango_probabilidad(1.0, P) == (0.85, 1.0)  # el último tramo no se pasa del 100%


def test_franjas_de_salud():
    j = jugador("a")
    maximo = P["salud"]["maximo"]
    intacto, golpeado = P["pvp"]["franjas_salud"]
    assert franja_salud(replace(j, salud=maximo * intacto), P) == "intacto"
    assert franja_salud(replace(j, salud=maximo * golpeado), P) == "golpeado"
    assert franja_salud(replace(j, salud=maximo * golpeado - 1), P) == "malherido"


def test_ficha_del_rival_muestra_lo_visible():
    a = jugador("a")
    d = jugador("d", secuaces=(Secuaz(1), Secuaz(2)), marca_hasta=T0 + H,
                punto_de_venta=Negocio(guardia_hasta=T0 + 24 * H))
    d = replace(d, lavadero=Negocio())
    v = ver_rival(a, d, T0, params=P)
    assert (v.nivel, v.banda, v.marcado, v.salud) == (6, 3, True, "intacto")
    assert v.probabilidad[1] - v.probabilidad[0] == P["pvp"]["ancho_probabilidad"]
    assert v.con_guardia == {"punto_de_venta": True, "lavadero": False}  # el depósito no guarda plata
    assert v.golpes["lavadero"] == rango_probabilidad(1.0, P)  # sin guardia sale bien
    assert v.motivo is None


def test_ficha_explica_por_que_no_se_puede_atacar():
    v = ver_rival(jugador("a", nivel=2), jugador("d", nivel=20), T0, params=P)
    assert v.motivo == "el rival está fuera de rango"


def test_sugeridos_en_rango_sin_novatos_y_estables_en_la_hora():
    a = jugador("a")
    rivales = [jugador(f"r{i}") for i in range(8)]
    rivales += [jugador("lejos", nivel=30), replace(jugador("novato", nivel=2), protegido=True,
                                                    creado=T0)]
    lista = sugeridos(a, rivales + [a], T0, random.Random(1), params=P)
    assert len(lista) == P["pvp"]["rivales_sugeridos"]
    assert not {"a", "lejos", "novato"} & set(lista)
    otra = sugeridos(a, list(reversed(rivales)), T0, random.Random(1), params=P)
    assert otra == lista  # el orden de entrada no cambia la lista
    assert hora_de_sugeridos(T0 + 59 * timedelta(minutes=1)) == T0
