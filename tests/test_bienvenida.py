import random
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas import bienvenida as b
from blot.reglas.estado import AccionInvalida, Negocio, Secuaz, nuevo_jugador
from blot.reglas.parametros import cargar
from blot.reglas.tiempo import avanzar

P = cargar()
T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)


def nuevo():
    return nuevo_jugador(T0, id="a", params=P)


def test_el_jugador_nuevo_arranca_la_bienvenida_y_la_ia_no():
    assert nuevo().bienvenida == "llegada"
    assert nuevo_jugador(T0, id="ia", es_ia=True, params=P).bienvenida is None


def test_cada_paso_pide_lo_suyo_antes_de_seguir():
    j = b.siguiente(nuevo(), params=P)  # la llegada se pasa sola
    assert j.bienvenida == "organizacion"
    with pytest.raises(AccionInvalida, match="fundar"):
        b.siguiente(j, params=P)
    j = b.siguiente(replace(j, nombre="Los Medina"), params=P)
    assert j.bienvenida == "primer_trabajo"


def test_el_primer_trabajo_dura_un_minuto_solo_esa_vez():
    j = replace(nuevo(), nombre="Los Medina", bienvenida="primer_trabajo")
    j = b.primer_trabajo(j, T0, random.Random(1), params=P)
    tr = j.trabajos[0]
    assert tr.acelerado and tr.fin - tr.inicio == timedelta(minutes=P["bienvenida"]["minutos_primer_trabajo"])
    with pytest.raises(AccionInvalida, match="en marcha"):
        b.primer_trabajo(j, T0, random.Random(1), params=P)
    j = avanzar(j, T0 + timedelta(minutes=2), params=P)
    assert b.siguiente(j, params=P).bienvenida == "cadena"


def test_el_primer_trabajo_solo_en_su_paso():
    with pytest.raises(AccionInvalida, match="otro paso"):
        b.primer_trabajo(nuevo(), T0, random.Random(1), params=P)


def test_cadena_y_secuaz_se_cumplen_con_lo_que_ya_existe():
    j = replace(nuevo(), bienvenida="cadena", punto_de_venta=Negocio())
    j = b.siguiente(j, params=P)
    assert j.bienvenida == "secuaz"
    with pytest.raises(AccionInvalida, match="secuaz"):
        b.siguiente(j, params=P)
    assert b.siguiente(replace(j, secuaces=(Secuaz(1),)), params=P).bienvenida == "pelea"


def test_la_pelea_de_practica_no_gasta_nada():
    j = replace(nuevo(), bienvenida="pelea")
    j = b.empezar_practica(j, T0, params=P)
    assert j.practica.poder_rival == pytest.approx(j.practica.poder_propio * P["bienvenida"]["poder_rival_practica"])
    rng = random.Random(3)
    j = b.ronda_practica(j, "atacar", rng, objeto="venda", params=P)
    while j.practica.final is None:
        j = b.ronda_practica(j, "atacar", rng, params=P)
    assert j.practica.usados == {"venda": 1}
    assert j.inventario == nuevo().inventario and j.energia == nuevo().energia
    with pytest.raises(AccionInvalida, match="terminó"):
        b.ronda_practica(j, "atacar", rng, params=P)
    assert b.siguiente(j, params=P).bienvenida == "defensa"


def test_en_la_practica_no_se_usa_lo_que_no_se_tiene():
    j = b.empezar_practica(replace(nuevo(), bienvenida="pelea"), T0, params=P)
    with pytest.raises(AccionInvalida, match="adrenalina"):
        b.ronda_practica(j, "atacar", random.Random(1), objeto="adrenalina", params=P)


def test_escapar_con_humo_termina_la_practica():
    j = b.empezar_practica(replace(nuevo(), bienvenida="pelea"), T0, params=P)
    j = b.ronda_practica(j, "escapar", random.Random(1), objeto="bomba_humo", params=P)
    assert j.practica.final == "escape" and j.practica.rondas[0].gano is None


def test_al_terminar_se_va_la_practica_y_saltar_corta_todo():
    j = replace(nuevo(), bienvenida="cierre")
    assert b.siguiente(j, params=P).bienvenida is None
    assert b.saltar(nuevo()).bienvenida is None
    with pytest.raises(AccionInvalida, match="terminó"):
        b.siguiente(b.saltar(nuevo()), params=P)


def test_el_primer_trabajo_guiado_siempre_sale_bien():
    j = replace(nuevo(), nombre="Los Medina", bienvenida="primer_trabajo")
    j = b.primer_trabajo(j, T0, random.Random(1), params=P)
    tr = j.trabajos[0]
    j = replace(j, trabajos=(replace(tr, dados=replace(tr.dados, exito=0.999)),))  # un dado de fracaso
    j = avanzar(j, T0 + timedelta(minutes=2), params=P)
    assert j.maestria["robar_muelle"] == 1 and j.sucio > nuevo().sucio
