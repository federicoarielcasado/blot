from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas.estado import AccionInvalida, nuevo_jugador
from blot.reglas.parametros import cargar
from blot.reglas.ranking import podio, tabla, vista
from blot.sim.simulacion import con_cambios

P = cargar()
T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)


def j(id, limpio=0, poderio=0.0, es_ia=False):
    return replace(nuevo_jugador(T0, id=id, es_ia=es_ia, params=P), limpio=limpio, poderio=poderio)


def test_tabla_de_patrimonio_ordenada_con_empates():
    t = tabla([j("a", 100), j("b", 300), j("c", 100)], "patrimonio", T0, params=P)
    assert [(f.posicion, f.id) for f in t] == [(1, "b"), (2, "a"), (2, "c")]


def test_la_ia_no_ocupa_el_podio():
    t = tabla([j("ia1", poderio=90, es_ia=True), j("a", poderio=50), j("ia2", poderio=40, es_ia=True),
               j("b", poderio=30), j("c", poderio=20), j("d", poderio=10)], "poderio", T0, params=P)
    assert t[0].id == "ia1" and t[0].es_ia  # aparece, marcada
    assert [f.id for f in podio(t, params=P)] == ["a", "b", "c"]


def test_vista_muestra_los_primeros_y_la_fila_propia():
    q = con_cambios(P, {"ranking.mostrar": 2})
    t = tabla([j(f"p{i}", limpio=i) for i in range(5)], "patrimonio", T0, params=q)
    primeros, propia = vista(t, "p0", params=q)
    assert [f.id for f in primeros] == ["p4", "p3"] and propia.posicion == 5
    assert vista(t, "p4", params=q)[1] is None


def test_ranking_desconocido():
    with pytest.raises(AccionInvalida):
        tabla([j("a")], "territorio", T0, params=P)


def test_el_ranking_congelado_no_retrocede_el_tiempo():
    """Un estado guardado después del cierre se toma tal cual, sin avanzar hacia atrás."""
    tarde = replace(j("a", 100), actualizado=T0 + timedelta(days=1))
    assert tabla([tarde], "patrimonio", T0, params=P)[0].id == "a"
