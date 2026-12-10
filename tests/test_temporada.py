from dataclasses import replace
from datetime import datetime, timedelta, timezone

from blot.reglas.estado import nuevo_jugador
from blot.reglas.parametros import cargar
from blot.reglas.temporada import dia, estado, fin, resumen, servidor_abierto, toca_aviso_mitad

P = cargar()
ZONA = timezone(timedelta(hours=P["temporada"]["zona_horaria"]))
INICIO = datetime(2027, 1, 4, 10, tzinfo=ZONA)  # día 1, a la apertura
H = timedelta(hours=1)


def test_dias_de_la_temporada_en_hora_local():
    assert dia(INICIO, INICIO, params=P) == 1
    assert dia(INICIO, datetime(2027, 1, 4, 23, 59, tzinfo=ZONA), params=P) == 1
    assert dia(INICIO, datetime(2027, 1, 5, 0, 1, tzinfo=ZONA), params=P) == 2
    # Medianoche local aunque en UTC ya sea otro día
    assert dia(INICIO, datetime(2027, 1, 5, 2, 30, tzinfo=timezone.utc), params=P) == 1


def test_cierre_el_ultimo_dia_a_las_22():
    cierre = fin(INICIO, params=P)
    assert dia(INICIO, cierre, params=P) == P["temporada"]["dias"]
    assert (cierre.hour, cierre.minute) == (22, 0)
    assert estado(INICIO, INICIO - H, params=P) == "por_empezar"
    assert estado(INICIO, cierre - timedelta(minutes=1), params=P) == "en_curso"
    assert estado(INICIO, cierre, params=P) == "cerrada"


def test_horario_del_servidor():
    assert servidor_abierto(INICIO, params=P)
    assert not servidor_abierto(INICIO - timedelta(minutes=1), params=P)
    assert not servidor_abierto(INICIO + 12 * H, params=P)  # 22:00


def test_aviso_de_mitad_desde_el_dia_7_hasta_el_cierre():
    d = P["temporada"]["aviso_dia"]
    assert not toca_aviso_mitad(INICIO, INICIO + (d - 2) * 24 * H, params=P)
    assert toca_aviso_mitad(INICIO, INICIO + (d - 1) * 24 * H, params=P)
    assert not toca_aviso_mitad(INICIO, fin(INICIO, params=P), params=P)


def test_resumen_personal():
    j = nuevo_jugador(INICIO, params=P)
    bronce = P["maestria"]["bronce"][0]
    j = replace(j, poderio=12.5, peleas={"gano": 3, "perdio": 1},
                maestria={"cobrar_deuda": bronce, "robar_muelle": 1})
    r = resumen(j, INICIO, params=P)
    assert r["peleas"] == {"gano": 3, "perdio": 1} and r["poderio"] == 12.5
    assert r["maestrias"] == {"cobrar_deuda": 1}
    assert r["patrimonio"] > 0
