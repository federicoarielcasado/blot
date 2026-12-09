from dataclasses import fields, replace
from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas.economia import (
    abrir,
    avanzar,
    carga_disponible,
    cobrar,
    lavar,
    mejorar,
    mejorar_cuartel,
    patrimonio,
    poner_guardia,
    sacar_guardia,
)
from blot.reglas.estado import AccionInvalida, Jugador, Negocio, nuevo_jugador
from blot.reglas.parametros import cargar

T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
H = timedelta(hours=1)
P = cargar()


def jugador(**cambios) -> Jugador:
    base = Jugador(actualizado=T0, sucio=0, limpio=0, energia=100.0, salud=100.0)
    return replace(base, **cambios)


# --- Estado inicial ------------------------------------------------------


def test_nuevo_jugador_recibe_el_kit():
    j = nuevo_jugador(T0)
    assert (j.sucio, j.limpio, j.energia, j.salud) == (2000, 0, 100, 100)
    assert j.deposito == Negocio()
    assert j.punto_de_venta is None and j.lavadero is None


def test_tipo_de_negocio_inexistente():
    with pytest.raises(AccionInvalida):
        abrir(nuevo_jugador(T0), "casino", T0)


def test_no_se_avanza_hacia_atras():
    with pytest.raises(ValueError):
        avanzar(jugador(), T0 - H)


# --- Cadena depósito → punto de venta -----------------------------------


def test_deposito_solo_produce_hasta_el_tope():
    j = nuevo_jugador(T0)
    assert avanzar(j, T0 + 10 * H).deposito.stock == pytest.approx(40)
    assert avanzar(j, T0 + 30 * H).deposito.stock == pytest.approx(96)  # 24 h × 4


def test_cadena_nivel_1_vende_y_acumula_el_sobrante():
    j = abrir(nuevo_jugador(T0), "punto_de_venta", T0)
    j = avanzar(j, T0 + 10 * H)
    assert j.punto_de_venta.caja == pytest.approx(3 * 40 * 10)
    assert j.deposito.stock == pytest.approx(10)  # sobra 1 caja por hora


def test_caja_llena_frena_la_venta_y_el_deposito_se_llena():
    j = abrir(nuevo_jugador(T0), "punto_de_venta", T0)
    a30 = avanzar(j, T0 + 30 * H)
    assert a30.punto_de_venta.caja == pytest.approx(2880)  # tope: 24 h × 3 × $40, a las 24 h
    assert a30.deposito.stock == pytest.approx(24 + 6 * 4)
    a100 = avanzar(j, T0 + 100 * H)
    assert a100.deposito.stock == pytest.approx(96)
    assert a100.punto_de_venta.caja == pytest.approx(2880)


def test_punto_de_venta_mas_rapido_vende_lo_que_sale_del_deposito():
    j = jugador(punto_de_venta=Negocio(nivel=2))  # vende 5/h, el depósito produce 4/h
    j = avanzar(j, T0 + 10 * H)
    assert j.punto_de_venta.caja == pytest.approx(4 * 40 * 10)
    assert j.deposito.stock == 0


def test_deposito_se_vacia_a_mitad_de_camino():
    j = jugador(deposito=Negocio(stock=10), punto_de_venta=Negocio(nivel=2))
    j = avanzar(j, T0 + 15 * H)
    # 10 h vendiendo 5/h hasta vaciar el depósito, después 5 h a 4/h
    assert j.punto_de_venta.caja == pytest.approx((50 + 20) * 40)
    assert j.deposito.stock == 0


def _iguales(a: Jugador, b: Jugador) -> None:
    for f in fields(Jugador):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if isinstance(x, Negocio):
            for g in fields(Negocio):
                vx, vy = getattr(x, g.name), getattr(y, g.name)
                assert vx == (pytest.approx(vy) if isinstance(vx, float) else vy), (f.name, g.name)
        else:
            assert x == (pytest.approx(y) if isinstance(x, float) else y), f.name


@pytest.mark.parametrize("pasos", [[50], [7] * 7 + [1], [0.5, 23.5, 1, 25], [1] * 50])
def test_entrar_mas_seguido_no_produce_mas(pasos):
    """Avanzar de una vez o en muchos pasos tiene que dar lo mismo."""
    j = jugador(
        sucio=1000,
        energia=10.0,
        salud=40.0,
        deposito=Negocio(stock=30),
        punto_de_venta=Negocio(nivel=2, guardia_hasta=T0 + 3 * H),
        lavadero=Negocio(stock=2000),
    )
    de_una = avanzar(j, T0 + 50 * H)
    t = T0
    for horas in pasos:
        t += horas * H
        j = avanzar(j, t)
    _iguales(j, de_una)


# --- Cobrar --------------------------------------------------------------


def test_cobrar_pasa_la_caja_al_sucio():
    j = abrir(nuevo_jugador(T0), "punto_de_venta", T0)  # queda con $1.200
    j = cobrar(j, T0 + 10 * H)
    assert j.sucio == 1200 + 1200
    assert j.punto_de_venta.caja == pytest.approx(0)


def test_cobrar_deja_la_fraccion_para_la_proxima():
    j = abrir(nuevo_jugador(T0), "punto_de_venta", T0)
    j = cobrar(j, T0 + 10.01 * H)  # caja de $1.201,20
    assert j.sucio == 1200 + 1201
    assert j.punto_de_venta.caja == pytest.approx(0.2)


# --- Lavado --------------------------------------------------------------


def test_lavadero_lava_de_a_poco_con_comision():
    j = lavar(jugador(sucio=3000, lavadero=Negocio()), 2500, T0)
    assert j.sucio == 500
    medio = avanzar(j, T0 + 12 * H)
    assert medio.lavadero.stock == pytest.approx(1250)
    assert medio.lavadero.caja == pytest.approx(1250 * 0.92)
    j = cobrar(j, T0 + 30 * H)
    assert j.lavadero.stock == pytest.approx(0)
    assert j.limpio == 2300


def test_lavadero_acepta_hasta_un_dia_de_capacidad():
    j = lavar(jugador(sucio=5000, lavadero=Negocio()), 2500, T0)
    with pytest.raises(AccionInvalida):
        lavar(j, 1, T0)
    j = avanzar(j, T0 + 12 * H)
    assert carga_disponible(j) == 1250
    assert lavar(j, 1250, T0 + 12 * H).lavadero.stock == pytest.approx(2500)


@pytest.mark.parametrize(
    "j, monto",
    [
        (jugador(sucio=1000), 500),  # sin lavadero
        (jugador(sucio=1000, lavadero=Negocio()), 0),
        (jugador(sucio=1000, lavadero=Negocio()), 1001),
    ],
)
def test_lavados_invalidos(j, monto):
    with pytest.raises(AccionInvalida):
        lavar(j, monto, T0)


# --- Barras --------------------------------------------------------------


def test_energia_y_salud_se_recargan_con_techo():
    j = jugador(energia=0.0, salud=0.0)
    assert avanzar(j, T0 + 14 * H).energia == pytest.approx(50)
    assert avanzar(j, T0 + 4 * H).salud == pytest.approx(50)
    tarde = avanzar(j, T0 + 40 * H)
    assert (tarde.energia, tarde.salud) == (100, 100)


# --- Abrir y mejorar -----------------------------------------------------


def test_abrir_punto_de_venta():
    j = abrir(nuevo_jugador(T0), "punto_de_venta", T0)
    assert j.sucio == 1200
    assert j.punto_de_venta == Negocio(nivel=1, invertido=800)


@pytest.mark.parametrize("tipo", ["deposito", "punto_de_venta"])
def test_no_se_abre_dos_veces(tipo):
    j = jugador(sucio=5000, punto_de_venta=Negocio())
    with pytest.raises(AccionInvalida):
        abrir(j, tipo, T0)


def test_abrir_sin_plata():
    with pytest.raises(AccionInvalida):
        abrir(jugador(sucio=1499), "lavadero", T0)


def test_mejorar_cobra_dinero_y_energia():
    j = mejorar(nuevo_jugador(T0), "deposito", T0)
    assert (j.sucio, j.energia) == (500, 90)
    assert (j.deposito.nivel, j.deposito.invertido) == (2, 1500)


def test_mejorar_no_cambia_la_produccion_pasada():
    j = mejorar(nuevo_jugador(T0), "deposito", T0 + 10 * H)  # 40 cajas a 4/h
    j = avanzar(j, T0 + 20 * H)
    assert j.deposito.stock == pytest.approx(40 + 10 * 6)


def test_mejora_a_nivel_4_se_paga_en_limpio():
    j = jugador(sucio=100_000, deposito=Negocio(nivel=3))
    with pytest.raises(AccionInvalida):
        mejorar(j, "deposito", T0)
    j = mejorar(replace(j, limpio=6000), "deposito", T0)
    assert (j.deposito.nivel, j.limpio, j.sucio) == (4, 0, 100_000)


@pytest.mark.parametrize(
    "j, tipo",
    [
        (jugador(sucio=5000, energia=9.0), "deposito"),  # sin energía
        (jugador(limpio=99_999, deposito=Negocio(nivel=5)), "deposito"),  # nivel máximo
        (jugador(sucio=5000), "punto_de_venta"),  # no está abierto
    ],
)
def test_mejoras_invalidas(j, tipo):
    with pytest.raises(AccionInvalida):
        mejorar(j, tipo, T0)


def test_mejorar_cuartel():
    j = mejorar_cuartel(nuevo_jugador(T0), T0)
    assert (j.cuartel, j.sucio, j.energia) == (2, 0, 90)
    with pytest.raises(AccionInvalida):
        mejorar_cuartel(j, T0)  # el nivel 3 cuesta $5.000
    with pytest.raises(AccionInvalida):
        mejorar_cuartel(jugador(sucio=10_000, cuartel=3), T0)


# --- Guardias ------------------------------------------------------------


def test_guardia_cobra_por_dia_adelantado():
    j = poner_guardia(nuevo_jugador(T0), "deposito", T0)
    assert j.sucio == 1800
    assert avanzar(j, T0 + 23 * H).sucio == 1800
    assert avanzar(j, T0 + 24 * H).sucio == 1600
    j = avanzar(j, T0 + 72 * H)
    assert j.sucio == 1200
    assert j.deposito.guardia_hasta == T0 + 96 * H


def test_guardia_sin_sueldo_se_va():
    j = poner_guardia(jugador(sucio=450), "deposito", T0)  # quedan 250: alcanza un día más
    assert avanzar(j, T0 + 47 * H).deposito.tiene_guardia
    j = avanzar(j, T0 + 48 * H)
    assert not j.deposito.tiene_guardia
    assert j.sucio == 50


def test_poner_y_sacar_guardia():
    j = poner_guardia(nuevo_jugador(T0), "deposito", T0)
    with pytest.raises(AccionInvalida):
        poner_guardia(j, "deposito", T0)
    j = sacar_guardia(j, "deposito", T0 + H)
    assert not j.deposito.tiene_guardia
    assert j.sucio == 1800  # no se devuelve
    with pytest.raises(AccionInvalida):
        sacar_guardia(j, "deposito", T0 + H)


# --- Patrimonio ----------------------------------------------------------


def test_patrimonio():
    j = jugador(
        sucio=1000,
        limpio=500,
        punto_de_venta=Negocio(invertido=800, caja=999),  # sin cobrar: no cuenta
        lavadero=Negocio(invertido=1500, stock=200, caja=100),
    )
    # limpio 500 + 100 lavado · invertido 2.300 · mitad de 1.000 + 200 sucios
    assert patrimonio(j) == 600 + 2300 + 600


def test_cargar_el_lavadero_no_baja_el_patrimonio():
    j = jugador(sucio=2000, lavadero=Negocio())
    assert patrimonio(lavar(j, 2000, T0)) == patrimonio(j)


def test_patrimonio_suma_cuartel_y_equipo():
    base = jugador(sucio=0, limpio=0)
    assert patrimonio(base) == 0
    con_cuartel = replace(base, cuartel=3)
    assert patrimonio(con_cuartel) == sum(P["cuartel"]["costo_mejora"])
    armas = P["armas"]["catalogo"]
    equipado = replace(base, inventario={"cuchillo": 1, "taladro": 1, "venda": 3, "sobre": 2})
    reventa_cuchillo = (armas["navaja"]["precio"] + armas["cuchillo"]["precio"]) // 2
    reventa_taladro = P["mercado"]["ferreteria"]["precios"]["taladro"] // 2
    assert patrimonio(equipado) == reventa_cuchillo + reventa_taladro  # vendas y botín no cuentan


def test_la_ia_gana_menos_por_venta():
    persona = jugador(punto_de_venta=Negocio(nivel=1), deposito=Negocio(nivel=1, stock=100))
    ia = replace(persona, es_ia=True)
    venta = P["negocios"]["punto_de_venta"]["produccion"][0] * P["economia"]["precio_caja"]
    assert cobrar(persona, T0 + H).sucio == venta
    assert cobrar(ia, T0 + H).sucio == int(venta * P["ia"]["multiplicador_ingresos"])
