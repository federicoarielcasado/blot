import random
from dataclasses import replace
from datetime import timedelta

from blot.reglas.temporada import fecha_local, hora_local
from blot.servidor import ia
from test_servidor import INICIO, P, entrar, mundo  # noqa: F401  (fixture)


def test_entradas_de_1_a_3_por_dia_dentro_del_horario():
    abre, cierra = P["temporada"]["horario_servidor"]
    for dia in range(5):
        fecha = fecha_local(INICIO, P) + timedelta(days=dia)
        hs = ia.horas("ia-x", fecha, P)
        assert 1 <= len(hs) <= 3 and hs == sorted(hs)
        assert all(abre <= hora_local(h, P).hour < cierra for h in hs)
        assert ia.horas("ia-x", fecha, P) == hs  # mismas horas aunque se reinicie el servidor
    proxima = ia.proxima_sesion("ia-x", INICIO, P)
    assert proxima > INICIO
    assert ia.proxima_sesion("ia-x", proxima, P) > proxima


def test_poblar_crea_rivales_distintos_con_agenda(mundo):  # noqa: F811
    _, _, repo = mundo
    ids = ia.poblar(repo, 20, INICIO, random.Random(1), P)
    rivales = [repo.leer(i) for i in ids]
    assert all(r.es_ia and not r.protegido and r.defensa and r.retrato for r in rivales)
    assert len({r.nombre for r in rivales}) == 20 and len({r.emblema for r in rivales}) == 20
    assert all(repo.proxima_de(i) > INICIO for i in ids)


def test_la_ia_juega_sus_sesiones_a_lo_largo_del_dia(mundo):  # noqa: F811
    cliente, reloj, repo = mundo
    app = cliente.app
    ids = ia.poblar(repo, 5, INICIO, random.Random(2), P)
    jugadas = 0
    for minuto in range(0, 12 * 60 + 10, 10):  # un día de servidor, de 10 a 22, cada 10 minutos
        reloj.t = INICIO + timedelta(minutes=minuto)
        jugadas += app.state.turno_ia()
    assert 5 <= jugadas <= 15
    for i in ids:
        j = repo.leer(i)
        assert j.trabajos or j.respeto > 0  # entró y puso la banda a trabajar
        assert repo.proxima_de(i) > reloj.t - timedelta(hours=1)


def test_la_ia_que_esta_peleando_entra_mas_tarde(mundo):  # noqa: F811
    cliente, reloj, repo = mundo
    i, = ia.poblar(repo, 1, INICIO, random.Random(3), P)
    yo = entrar(cliente, repo)
    mi_id = cliente.get("/estado", headers=yo).json()["jugador"]["id"]
    with repo.bloquear(mi_id, i) as lote:
        lote.guardar(replace(lote[mi_id], nivel=6, protegido=False))
        lote.guardar(replace(lote[i], nivel=6))
    reloj.t = max(reloj.t, repo.proxima_de(i))  # el reloj nunca va para atrás
    r = cliente.post("/pelea", json={"rival": i}, headers=yo)
    assert r.status_code == 200, r.json()
    assert cliente.app.state.turno_ia() == 0
    assert repo.proxima_de(i) == reloj.t + ia.REINTENTO
