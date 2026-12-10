from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas.banda import armar_guardia, equipar
from blot.reglas.combate import (
    bajo_llave,
    expuesto,
    botin_posible,
    cerrar,
    iniciar,
    jugar_ronda,
    motivo_no_puede_atacar,
    poder_miembro,
    programar_defensa,
)
from blot.reglas.economia import poner_guardia
from blot.reglas.estado import (
    JEFE,
    AccionInvalida,
    Negocio,
    RegistroPelea,
    ReglaDefensa,
    Secuaz,
    nuevo_jugador,
)
from blot.reglas.parametros import cargar

T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
H = timedelta(hours=1)
P = cargar()


class DadoFijo:
    """Un `random.Random` falso: devuelve los valores dados y después repite el último."""

    def __init__(self, *valores):
        self.valores = list(valores)

    def random(self):
        return self.valores.pop(0) if len(self.valores) > 1 else self.valores[0]


GANA = DadoFijo(0.0)  # el atacante gana cada choque y no pasa nada al cerrar
PIERDE = DadoFijo(0.999)


def jugador(id, **cambios):
    base = replace(nuevo_jugador(T0, id=id), protegido=False, sucio=0, nivel=5)
    return replace(base, **cambios)


def pelear(a, d, rng, **kw):
    """Inicia y juega rondas de «atacar» hasta que termine."""
    a, d, pelea = iniciar(a, d, T0, **kw)
    while pelea.final is None:
        pelea = jugar_ronda(pelea, "atacar", rng)
    return a, d, pelea


# --- Poder y equipo ------------------------------------------------------


def test_poder_segun_arma_y_enfoque():
    j = nuevo_jugador(T0)  # el jefe arranca con la navaja
    assert poder_miembro(j, JEFE, "frontal", P) == pytest.approx(10 + 2 * 0.8)
    assert poder_miembro(j, JEFE, "sigilo", P) == pytest.approx(10 + 2 * 1.3)
    j = replace(j, secuaces=(Secuaz(1),), equipo={1: "pistola_silenciada"})
    assert poder_miembro(j, 1, "sigilo", P) == pytest.approx(6 + 5 * 1.3)


def test_equipar_solo_armas_propias_y_libres():
    j = nuevo_jugador(T0)
    j = replace(j, secuaces=(Secuaz(1),))
    with pytest.raises(AccionInvalida, match="libre"):
        equipar(j, 1, "navaja", T0)  # la única navaja la tiene el jefe
    j = equipar(equipar(j, JEFE, None, T0), 1, "navaja", T0)
    assert j.equipo == {1: "navaja"}
    with pytest.raises(AccionInvalida):
        equipar(j, 1, "pistola", T0)


def test_armar_guardia_usa_el_inventario():
    j = replace(nuevo_jugador(T0), inventario={"pistola": 1})
    j = poner_guardia(j, "deposito", T0)
    j = armar_guardia(j, "deposito", "pistola", T0)
    assert j.deposito.guardia_arma == "pistola"
    with pytest.raises(AccionInvalida):
        equipar(j, JEFE, "pistola", T0)


# --- Quién puede atacar a quién ------------------------------------------


def test_novato_protegido_las_primeras_48_horas():
    a, d = jugador("a", nivel=1), nuevo_jugador(T0, id="d")
    assert "novato" in motivo_no_puede_atacar(a, d, T0, None, P)
    assert motivo_no_puede_atacar(a, d, T0 + 48 * H, None, P) is None


def test_atacar_a_un_jugador_quita_la_proteccion():
    a = replace(nuevo_jugador(T0, id="a"))
    ia = replace(nuevo_jugador(T0, id="ia", es_ia=True))
    a2, _, _ = iniciar(a, ia, T0)
    assert a2.protegido and a2.energia == 90
    otro = jugador("b", nivel=1)
    a3, _, _ = iniciar(a, otro, T0)
    assert not a3.protegido


def test_rango_y_venganza():
    a, d = jugador("a", nivel=10), jugador("d", nivel=5)
    assert "rango" in motivo_no_puede_atacar(a, d, T0, None, P)
    a = replace(a, historial=(RegistroPelea("d", T0 - H, "defensa", "ataque", "perdio", -50),))
    assert motivo_no_puede_atacar(a, d, T0, None, P) is None


@pytest.mark.parametrize("cambios", [{"salud": 29.0}, {"energia": 9.0}])
def test_salud_y_energia_minimas(cambios):
    assert motivo_no_puede_atacar(jugador("a", **cambios), jugador("d"), T0, None, P) is not None


# --- Rondas --------------------------------------------------------------


def test_cuatro_choques_ganados_terminan_la_pelea():
    _, _, pelea = pelear(jugador("a"), jugador("d"), GANA)
    assert pelea.final == "gana_atacante"
    assert len(pelea.rondas) == 4
    assert pelea.defensor.salud == 0


def test_escape():
    _, _, pelea = iniciar(jugador("a"), jugador("d"), T0)
    assert jugar_ronda(pelea, "escapar", DadoFijo(0.5)).final == "escape"
    fallido = jugar_ronda(pelea, "escapar", DadoFijo(0.9))
    assert fallido.final is None and fallido.atacante.salud == 75


def test_bomba_de_humo_asegura_el_escape():
    _, _, pelea = iniciar(jugador("a"), jugador("d"), T0)
    pelea = jugar_ronda(pelea, "escapar", DadoFijo(0.99), objeto="bomba_humo")
    assert pelea.final == "escape"
    assert pelea.atacante.objetos["bomba_humo"] == 0


def test_la_segunda_venda_rinde_la_mitad():
    _, _, pelea = iniciar(jugador("a", salud=40.0), jugador("d"), T0)
    pelea = jugar_ronda(pelea, "atacar", GANA, objeto="venda")
    assert pelea.atacante.salud == 70
    pelea = jugar_ronda(pelea, "atacar", GANA, objeto="venda")
    assert pelea.atacante.salud == 85


def test_objeto_que_no_tiene():
    _, _, pelea = iniciar(jugador("a"), jugador("d"), T0)
    with pytest.raises(AccionInvalida):
        jugar_ronda(pelea, "atacar", GANA, objeto="adrenalina")


def test_defensa_programada_primera_ronda():
    d = programar_defensa(
        jugador("d", inventario={"adrenalina": 1}),
        [ReglaDefensa("primera_ronda", "adrenalina")],
    )
    _, _, pelea = iniciar(jugador("a"), d, T0)
    sin_regla = jugar_ronda(iniciar(jugador("a"), jugador("d"), T0)[2], "atacar", GANA)
    r1 = jugar_ronda(pelea, "atacar", GANA)
    assert r1.rondas[0].defensa == "adrenalina"
    assert r1.rondas[0].probabilidad < sin_regla.rondas[0].probabilidad
    r2 = jugar_ronda(r1, "atacar", GANA)
    assert r2.rondas[1].defensa is None


def test_defensa_bomba_de_humo_con_salud_baja():
    d = programar_defensa(
        jugador("d", salud=45.0, inventario={"bomba_humo": 1}),
        [ReglaDefensa("salud_bajo_50", "bomba_humo")],
    )
    _, _, pelea = iniciar(jugador("a"), d, T0)
    assert jugar_ronda(pelea, "atacar", GANA).final == "humo"


def test_mas_de_dos_reglas():
    reglas = [ReglaDefensa("primera_ronda", "venda")] * 3
    with pytest.raises(AccionInvalida):
        programar_defensa(jugador("d"), reglas)


# --- Cierre de un ataque -------------------------------------------------


ESCALA = P["pvp"]["ataques_repetidos"]  # lo que se roba del sucio: primer ataque, segundo...


def test_ganar_roba_parte_del_sucio_y_marca_al_rival():
    a, d, pelea = pelear(jugador("a"), jugador("d", sucio=1000, limpio=5000), GANA)
    a, d, res = cerrar(a, d, pelea, T0, GANA)
    robado = int(1000 * ESCALA[0])
    assert (res.botin, a.sucio, d.sucio, d.limpio) == (robado, robado, 1000 - robado, 5000)
    assert d.marca_hasta == T0 + 3 * H
    assert a.respeto == 30 and a.poderio == 10
    assert d.respeto == 5
    assert a.historial[-1].resultado == "gano" and d.historial[-1].plata == -robado


def test_ataques_repetidos_y_marca_rinden_menos():
    a, d = jugador("a"), jugador("d", sucio=1000)
    a, d, pelea = pelear(a, d, GANA)
    a, d, _ = cerrar(a, d, pelea, T0, GANA)
    a = replace(a, salud=100.0, energia=100.0)
    a, d, pelea = pelear(a, d, GANA)
    a, d, res = cerrar(a, d, pelea, T0, GANA)
    resto = 1000 - int(1000 * ESCALA[0])
    assert res.botin == int(resto * ESCALA[1] * 0.5)  # segundo ataque del día, rival marcado


def test_tope_del_defensor():
    perdidas = tuple(
        RegistroPelea(f"x{k}", T0 - H, "defensa", "ataque", "perdio", -10) for k in range(3)
    )
    a, d, pelea = pelear(jugador("a"), jugador("d", sucio=1000, historial=perdidas), GANA)
    _, _, res = cerrar(a, d, pelea, T0, GANA)
    assert res.botin == 0 and res.respeto_atacante == 30


def test_perder_el_ataque_cuesta_plata():
    a, d, pelea = pelear(jugador("a", sucio=1000), jugador("d"), PIERDE)
    a, d, res = cerrar(a, d, pelea, T0, PIERDE)
    assert pelea.final == "gana_defensor"
    assert (res.botin, a.sucio, d.sucio) == (-100, 900, 100)
    assert a.marca_hasta == T0 + 3 * H
    assert d.poderio == 5


def test_escapar_no_es_derrota():
    a, d, pelea = iniciar(jugador("a", sucio=1000), jugador("d", sucio=1000), T0)
    pelea = jugar_ronda(pelea, "escapar", DadoFijo(0.1))
    a, d, res = cerrar(a, d, pelea, T0, GANA)
    assert (res.botin, a.sucio, a.marca_hasta) == (0, 1000, None)
    assert d.poderio == 5


def test_humo_del_defensor_da_la_mitad():
    d = programar_defensa(
        jugador("d", sucio=1000, inventario={"bomba_humo": 1}),
        [ReglaDefensa("primera_ronda", "bomba_humo")],
    )
    a, d, pelea = pelear(jugador("a"), d, GANA)
    a, d, res = cerrar(a, d, pelea, T0, GANA)
    assert res.botin == int(1000 * ESCALA[0] * P["combate"]["humo_botin"])
    assert a.poderio == 0 and a.respeto == 0


def test_secuaz_herido_al_perder():
    d = jugador("d", secuaces=(Secuaz(1),))
    a, d, pelea = pelear(jugador("a"), d, GANA)
    _, d, res = cerrar(a, d, pelea, T0, DadoFijo(0.0))  # herido seguro, roba objeto seguro
    assert res.heridos == (1,)
    assert d.secuaces[0].herido_hasta == T0 + 6 * H
    assert res.objeto_robado == "venda"


# --- Golpes a negocios ---------------------------------------------------


COFRE = P["pvp"]["bajo_llave_horas"] * P["negocios"]["punto_de_venta"]["produccion"][0] * 40


def con_caja(id, guardia=False, **cambios):
    """Punto de venta de nivel 1 con $1000 expuestos por encima de lo bajo llave."""
    pv = Negocio(caja=COFRE + 1000.0, guardia_hasta=T0 + 24 * H if guardia else None)
    return jugador(id, punto_de_venta=pv, **cambios)


def test_golpe_sin_guardia_sale_solo():
    a, d, pelea = iniciar(jugador("a"), con_caja("d"), T0, negocio="punto_de_venta")
    assert pelea.final == "gana_atacante" and pelea.rondas == ()
    a, d, res = cerrar(a, d, pelea, T0, GANA)
    assert (res.botin, a.sucio, d.punto_de_venta.caja) == (500, 500, COFRE + 500)
    assert a.poderio == 10 * 0.5 and a.respeto == 15


def test_golpe_con_guardia_lo_deja_herido():
    a, d, pelea = pelear(jugador("a"), con_caja("d", guardia=True), GANA, negocio="punto_de_venta")
    assert len(pelea.rondas) == 4
    a, d, _ = cerrar(a, d, pelea, T0, GANA)
    assert d.punto_de_venta.guardia_herido_hasta == T0 + 6 * H
    assert not d.punto_de_venta.defendido(T0 + H)


def test_resguardar_caja_y_llamar_a_la_banda():
    reglas = [ReglaDefensa("en_negocio", "llamar_banda"), ReglaDefensa("en_negocio", "resguardar_caja")]
    d = programar_defensa(con_caja("d", guardia=True), reglas)
    _, _, pelea = iniciar(jugador("a"), d, T0, negocio="punto_de_venta")
    pelea = jugar_ronda(pelea, "atacar", GANA)
    pelea = jugar_ronda(pelea, "atacar", GANA)
    assert [r.defensa for r in pelea.rondas] == ["llamar_banda", "resguardar_caja"]
    while pelea.final is None:
        pelea = jugar_ronda(pelea, "atacar", GANA)
    _, _, res = cerrar(jugador("a"), d, pelea, T0, GANA)
    assert res.botin == 250


def test_golpe_a_negocio_que_no_tiene():
    with pytest.raises(AccionInvalida):
        iniciar(jugador("a"), jugador("d"), T0, negocio="lavadero")


def test_botin_posible_coincide_con_lo_que_se_lleva():
    atk = replace(nuevo_jugador(T0, id="a", es_ia=True), nivel=5)
    de = replace(nuevo_jugador(T0, id="d", es_ia=True), nivel=5, sucio=12_345)
    esperado = botin_posible(atk, de, T0, params=P)
    assert esperado == int(12_345 * P["pvp"]["ataques_repetidos"][0])
    atk2, de2, pelea = iniciar(atk, de, T0, params=P)
    pelea = replace(pelea, final="gana_atacante")
    _, _, res = cerrar(atk2, de2, pelea, T0, DadoFijo(0.99), params=P)
    assert res.botin == esperado
    de = replace(de, punto_de_venta=Negocio(nivel=1, caja=COFRE + 801.0))
    assert botin_posible(atk, de, T0, "punto_de_venta", params=P) == 400
    assert botin_posible(atk, de, T0, "lavadero", params=P) == 0


def test_golpes_respetan_la_marca_y_el_tope_del_defensor():
    atk = replace(nuevo_jugador(T0, id="a", es_ia=True), nivel=5)
    de = replace(nuevo_jugador(T0, id="d", es_ia=True), nivel=5,
                 punto_de_venta=Negocio(nivel=1, caja=COFRE + 1000.0))
    assert botin_posible(atk, de, T0, "punto_de_venta", params=P) == 500
    marcado = replace(de, marca_hasta=T0 + H)
    assert botin_posible(atk, marcado, T0, "punto_de_venta", params=P) == 250
    perdidas = tuple(
        RegistroPelea(f"r{i}", T0 - H, "defensa", "golpe", "perdio", -100)
        for i in range(P["pvp"]["tope_derrotas_diarias"])
    )
    tope = replace(de, historial=perdidas)
    assert botin_posible(atk, tope, T0, "punto_de_venta", params=P) == 0
    a2, d2, pelea = iniciar(atk, tope, T0, negocio="punto_de_venta", params=P)
    _, d3, res = cerrar(a2, d2, pelea, T0, DadoFijo(0.99), params=P)
    assert res.botin == 0 and d3.punto_de_venta.caja == COFRE + 1000.0


def test_bajo_llave_protege_las_primeras_horas_de_produccion():
    horas = P["pvp"]["bajo_llave_horas"]
    por_hora = P["negocios"]["punto_de_venta"]["produccion"][1] * P["economia"]["precio_caja"]
    lleno = Negocio(nivel=2, caja=horas * por_hora + 500)
    assert bajo_llave("punto_de_venta", lleno, P) == horas * por_hora
    assert expuesto("punto_de_venta", lleno, P) == 500
    poco = Negocio(nivel=2, caja=horas * por_hora * 0.9)
    assert bajo_llave("punto_de_venta", poco, P) == poco.caja and expuesto("punto_de_venta", poco, P) == 0
    atk = replace(nuevo_jugador(T0, id="a", es_ia=True), nivel=5)
    de = replace(nuevo_jugador(T0, id="d", es_ia=True), nivel=5, punto_de_venta=poco)
    assert botin_posible(atk, de, T0, "punto_de_venta", params=P) == 0
    assert bajo_llave("deposito", Negocio(nivel=3, stock=500), P) == 0
    assert expuesto("deposito", Negocio(nivel=3, stock=500), P) == 0


def test_golpe_al_lavadero_se_lleva_sucio_cargado_y_no_lo_lavado():
    cap_hora = P["negocios"]["lavadero"]["capacidad"][0] / 24
    llave = P["pvp"]["bajo_llave_horas"] * cap_hora
    lav = Negocio(nivel=1, stock=llave + 1000, caja=5000.0)
    atk = replace(nuevo_jugador(T0, id="a", es_ia=True), nivel=5)
    de = replace(nuevo_jugador(T0, id="d", es_ia=True), nivel=5, lavadero=lav)
    assert botin_posible(atk, de, T0, "lavadero", params=P) == 500
    a2, d2, pelea = iniciar(atk, de, T0, negocio="lavadero", params=P)
    assert pelea.final == "gana_atacante"  # sin guardia
    a3, d3, res = cerrar(a2, d2, pelea, T0, DadoFijo(0.99), params=P)
    assert res.botin == 500 and a3.sucio == atk.sucio + 500
    assert d3.lavadero.caja == pytest.approx(5000.0)
    assert d3.lavadero.stock == pytest.approx(llave + 500)


def test_poder_del_guardia_y_refuerzo_de_la_banda():
    from blot.reglas.combate import poder_guardia

    g = P["guardia"]
    n = Negocio(guardia_hasta=T0 + 24 * H, guardia_arma="pistola")
    arma = P["armas"]["catalogo"]["pistola"]["poder"]
    assert poder_guardia(n, P) == pytest.approx((g["poder_base"] + arma) * g["multiplicador"])
    d = con_caja("d", guardia=True, secuaces=(Secuaz(1),))
    _, _, pelea = iniciar(jugador("a"), d, T0, negocio="punto_de_venta")
    banda = P["jugador"]["poder_base"] + P["armas"]["catalogo"]["navaja"]["poder"] + P["secuaces"]["poder_base"]
    assert pelea.refuerzo == pytest.approx(banda * g["refuerzo_banda"])


def test_las_peleas_se_cuentan_en_la_temporada():
    import random

    a, d, pelea = iniciar(jugador("a"), con_caja("d"), T0, negocio="punto_de_venta")
    a, d, _ = cerrar(a, d, pelea, T0, random.Random(0))
    assert a.peleas == {"gano": 1} and d.peleas == {"perdio": 1}


def test_el_deposito_no_se_golpea():
    from blot.reglas.combate import motivo_no_puede_atacar
    a, d = jugador("a"), jugador("d")
    assert "mercadería" in motivo_no_puede_atacar(a, d, T0, "deposito", P)
