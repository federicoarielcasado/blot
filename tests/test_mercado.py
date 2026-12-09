import random
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas import cola
from blot.reglas.banda import equipar
from blot.reglas.estado import JEFE, AccionInvalida, Secuaz, nuevo_jugador
from blot.reglas.mercado import (
    comprar,
    costo,
    curar,
    curar_secuaz,
    mejorar_arma,
    precio_salud,
    precio_secuaz,
    vender,
)
from blot.reglas.parametros import cargar
from blot.reglas.trabajos import encolar

T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
H = timedelta(hours=1)
P = cargar()
ARMAS = P["armas"]["catalogo"]


def jugador(**cambios):
    return replace(nuevo_jugador(T0), **{"sucio": 10_000, "limpio": 10_000, **cambios})


def test_cada_puesto_cobra_en_su_plata():
    j = comprar(jugador(), "pistola", T0, params=P)
    assert j.sucio == 10_000 - ARMAS["pistola"]["precio"] and j.limpio == 10_000
    assert j.inventario["pistola"] == 1
    precio_taladro = P["mercado"]["ferreteria"]["precios"]["taladro"]
    j = comprar(j, "taladro", T0, params=P)
    assert j.limpio == 10_000 - precio_taladro
    j = comprar(j, "venda", T0, cantidad=2, params=P)
    assert j.inventario["venda"] == P["jugador"]["kit_objetos"]["venda"] + 2


def test_no_se_compra_lo_que_no_esta_a_la_venta():
    for articulo in ("cuchillo", "sobre", "ganzua", "adrenalina", "misil"):
        with pytest.raises(AccionInvalida):
            comprar(jugador(), articulo, T0, params=P)
    with pytest.raises(AccionInvalida):
        comprar(jugador(sucio=100), "pistola", T0, params=P)


def test_mejorar_arma_libre_y_en_uso():
    j = mejorar_arma(jugador(), "navaja", T0, params=P)  # la navaja del kit la lleva el jefe
    assert j.inventario.get("navaja", 0) == 0 and j.inventario["cuchillo"] == 1
    assert j.equipo[JEFE] == "cuchillo"
    assert j.sucio == 10_000 - ARMAS["cuchillo"]["precio"]
    j = comprar(j, "pistola", T0, params=P)
    j = mejorar_arma(j, "pistola", T0, params=P)  # libre: nadie cambia de arma
    assert j.inventario["pistola_silenciada"] == 1 and j.equipo[JEFE] == "cuchillo"
    with pytest.raises(AccionInvalida):
        mejorar_arma(j, "pistola_silenciada", T0, params=P)  # no hay nivel 3 en el MVP
    with pytest.raises(AccionInvalida):
        mejorar_arma(j, "escopeta_recortada", T0, params=P)  # no la tiene


def test_vender_a_la_mitad_de_lo_que_costo():
    j = comprar(jugador(), "pistola", T0, params=P)
    j = mejorar_arma(j, "pistola", T0, params=P)
    antes = j.sucio
    j = vender(j, "pistola_silenciada", T0, params=P)
    total = ARMAS["pistola"]["precio"] + ARMAS["pistola_silenciada"]["precio"]
    assert costo("pistola_silenciada", P) == total
    assert j.sucio == antes + total // 2 and j.inventario["pistola_silenciada"] == 0
    j = comprar(j, "tableta", T0, params=P)
    limpio = j.limpio
    j = vender(j, "tableta", T0, params=P)
    assert j.limpio == limpio + P["mercado"]["ferreteria"]["precios"]["tableta"] // 2


def test_no_se_vende_lo_que_esta_en_uso_ni_el_botin():
    j = jugador()
    with pytest.raises(AccionInvalida):
        vender(j, "navaja", T0, params=P)  # la lleva el jefe
    j = equipar(j, JEFE, None, T0, params=P)
    assert vender(j, "navaja", T0, params=P).inventario["navaja"] == 0
    for articulo in ("venda", "bomba_humo"):
        with pytest.raises(AccionInvalida):
            vender(j, articulo, T0, params=P)


def test_medico_cura_la_salud_y_cobra_mas_con_el_nivel():
    j = jugador(salud=40.0, nivel=5)
    precio = precio_salud(j, 60, P)
    assert precio > precio_salud(replace(j, nivel=1), 60, P)
    curado = curar(j, "limpio", T0, params=P)
    assert curado.salud == P["salud"]["maximo"] and curado.limpio == 10_000 - precio
    with pytest.raises(AccionInvalida):
        curar(curado, "sucio", T0, params=P)  # ya está llena
    with pytest.raises(AccionInvalida):
        curar(j, "cripto", T0, params=P)


def test_medico_cura_secuaz_y_destraba_la_cola():
    herido = Secuaz(id=1, herido_hasta=T0 + 5 * H)
    j = jugador(secuaces=(herido,), nivel=4)
    # extorsionar (nivel 2) pide 2 miembros: con el secuaz herido espera en la cola.
    j = encolar(j, "extorsionar", T0, random.Random(1), params=P)
    assert cola.en_cola(j) and not cola.en_curso(j)
    j = curar_secuaz(j, 1, "sucio", T0, params=P)
    assert j.sucio == 10_000 - precio_secuaz(j, P)
    assert not j.secuaces[0].herido(T0)
    assert cola.en_curso(j)
    with pytest.raises(AccionInvalida):
        curar_secuaz(j, 1, "sucio", T0, params=P)  # ya está sano
