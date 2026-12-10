from dataclasses import replace
from datetime import timedelta

import pytest

from blot.reglas.estado import Negocio

from test_servidor import INICIO, P, entrar, mundo  # noqa: F401  (fixture)


def ids(cliente, *cabeceras):
    return [cliente.get("/estado", headers=h).json()["jugador"]["id"] for h in cabeceras]


def sin_proteccion(repo, *jugadores, **cambios):
    with repo.bloquear(*jugadores) as lote:
        for j in jugadores:
            lote.guardar(replace(lote[j], nivel=6, protegido=False, **cambios))


@pytest.fixture
def dos(mundo):  # noqa: F811
    cliente, reloj, repo = mundo
    a, b = entrar(cliente, repo), entrar(cliente, repo)
    id_a, id_b = ids(cliente, a, b)
    sin_proteccion(repo, id_a, id_b)
    return cliente, reloj, repo, (a, id_a), (b, id_b)


def test_pelea_por_rondas_bloquea_a_los_dos_hasta_terminar(dos):
    cliente, _, repo, (a, id_a), (b, id_b) = dos
    r = cliente.post("/pelea", json={"rival": id_b}, headers=a)
    assert r.status_code == 200, r.json()
    pelea = r.json()["pelea"]
    assert pelea["rol"] == "atacante" and set(pelea["rival"]) == {"salud"}  # del rival, solo la salud
    assert cliente.post("/acciones/cobrar", headers=b).status_code == 409
    assert cliente.post("/acciones/cobrar", headers=a).status_code == 409
    assert cliente.get("/estado", headers=b).json()["pelea"]["rol"] == "defensor"
    for _ in range(50):
        r = cliente.post("/pelea/ronda", json={"accion": "atacar"}, headers=a)
        assert r.status_code == 200
        if r.json()["resultado"]:
            break
    resultado = r.json()["resultado"]
    assert resultado["final"] in ("gana_atacante", "gana_defensor")
    assert all("probabilidad" not in ronda for ronda in r.json()["pelea"]["rondas"])  # solo el rango
    assert cliente.post("/acciones/cobrar", headers=b).status_code == 200
    assert sum(repo.leer(id_a).peleas.values()) == 1
    assert cliente.post("/pelea/ronda", json={"accion": "atacar"}, headers=a).status_code == 409


def test_pelea_abandonada_se_resuelve_sola(dos):
    cliente, reloj, repo, (a, id_a), (b, id_b) = dos
    assert cliente.post("/pelea", json={"rival": id_b}, headers=a).status_code == 200
    reloj.t += timedelta(minutes=P["pvp"]["pelea_minutos"] + 1)
    r = cliente.get("/estado", headers=b)  # el defensor entra y ya está libre
    assert r.json()["pelea"] is None
    assert sum(repo.leer(id_b).peleas.values()) == 1


def test_un_rival_en_pelea_no_se_puede_atacar(dos):
    cliente, _, repo, (a, id_a), (b, id_b) = dos
    c = entrar(cliente, repo)
    id_c, = ids(cliente, c)
    sin_proteccion(repo, id_c)
    assert cliente.post("/pelea", json={"rival": id_b}, headers=a).status_code == 200
    assert cliente.post("/pelea", json={"rival": id_b}, headers=c).status_code == 409


def test_golpe_sin_guardia_sale_bien_en_el_acto(dos):
    cliente, _, repo, (a, id_a), (b, id_b) = dos
    sin_proteccion(repo, id_b, punto_de_venta=Negocio(caja=5000))
    r = cliente.post("/pelea", json={"rival": id_b, "negocio": "punto_de_venta"}, headers=a)
    assert r.json()["resultado"]["final"] == "gana_atacante" and r.json()["pelea"] is None
    r = cliente.post("/pelea", json={"rival": id_b, "negocio": "deposito"}, headers=a)
    assert r.status_code == 400 and "mercadería" in r.json()["detail"]


def test_novatos_protegidos_y_errores_de_reglas(mundo):  # noqa: F811
    cliente, _, repo = mundo
    a, b = entrar(cliente, repo), entrar(cliente, repo)
    _, id_b = ids(cliente, a, b)
    r = cliente.post("/pelea", json={"rival": id_b}, headers=a)
    assert r.status_code == 400 and "novato" in r.json()["detail"]
    assert cliente.post("/pelea", json={"rival": "nadie"}, headers=a).status_code == 404


def test_rivales_sugeridos_y_ficha(dos):
    cliente, _, _, (a, id_a), (b, id_b) = dos
    r = cliente.get("/rivales", headers=a).json()
    assert [f["id"] for f in r["sugeridos"]] == [id_b]
    assert r["sugeridos"][0]["probabilidad"] and "salud" in r["sugeridos"][0]
    f = cliente.get(f"/rivales/{id_b}", headers=a).json()
    assert f["nivel"] == 6 and f["motivo"] is None


def test_ranking_y_cierre(dos):
    cliente, reloj, repo, (a, id_a), (b, id_b) = dos
    with repo.bloquear(id_a) as lote:
        lote.guardar(replace(lote[id_a], limpio=50_000, nombre="Los Paz"))
    r = cliente.get("/ranking/patrimonio", headers=b).json()
    assert r["filas"][0]["id"] == id_a and r["filas"][0]["nombre"] == "Los Paz"
    assert r["podio"][0]["id"] == id_a and r["propia"] is None
    assert cliente.get("/ranking/territorio", headers=b).status_code == 400
    assert cliente.get("/cierre", headers=a).status_code == 409
    reloj.t = INICIO + timedelta(days=P["temporada"]["dias"], hours=1)
    cierre = cliente.get("/cierre", headers=a).json()
    assert cierre["podios"]["patrimonio"][0]["nombre"] == "Los Paz"
    assert cierre["resumen"]["patrimonio"] >= 50_000
