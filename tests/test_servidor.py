from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from blot.reglas.parametros import cargar
from blot.servidor.app import Config, crear_app

P = cargar()
ZONA = timezone(timedelta(hours=P["temporada"]["zona_horaria"]))
INICIO = datetime(2027, 1, 4, 10, tzinfo=ZONA)
EMBLEMA = {"marco": "escudo", "color": "ocre", "estilo": "lleno", "simbolo": "ancla"}


class Reloj:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def mundo():
    reloj = Reloj(INICIO + timedelta(hours=1))
    app = crear_app(Config(inicio=INICIO, reloj=reloj, params=P, ia_cada=None))
    return TestClient(app), reloj, app.state.repo


def entrar(cliente, repo):
    codigo, = repo.crear_invitaciones(1)
    r = cliente.post("/ingresar", json={"codigo": codigo})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_ingresar_y_ver_el_estado(mundo):
    cliente, _, repo = mundo
    yo = entrar(cliente, repo)
    r = cliente.get("/estado", headers=yo)
    assert r.status_code == 200
    datos = r.json()
    assert datos["jugador"]["sucio"] == P["jugador"]["kit_efectivo_sucio"]
    assert len(datos["jugador"]["candidatos"]) == P["secuaces"]["candidatos_por_dia"]
    assert datos["temporada"]["dia"] == 1 and datos["temporada"]["estado"] == "en_curso"
    assert "robar_muelle" in datos["trabajos_disponibles"]


def test_sin_token_no_hay_estado(mundo):
    cliente, _, _ = mundo
    assert cliente.get("/estado").status_code == 401
    assert cliente.get("/estado", headers={"Authorization": "Bearer nada"}).status_code == 401


def test_acciones_cambian_el_estado_y_los_errores_se_explican(mundo):
    cliente, reloj, repo = mundo
    yo = entrar(cliente, repo)
    r = cliente.post("/acciones/encolar", json={"trabajo": "robar_muelle"}, headers=yo)
    assert r.status_code == 200
    trabajos = r.json()["jugador"]["trabajos"]
    assert trabajos and "dados" not in trabajos[0]  # el azar no se muestra
    assert cliente.post("/acciones/abrir", json={"tipo": "lavadero"}, headers=yo).status_code == 200
    r = cliente.post("/acciones/abrir", json={"tipo": "lavadero"}, headers=yo)
    assert r.status_code == 400 and "ya tenés" in r.json()["detail"]
    assert cliente.post("/acciones/volar", json={}, headers=yo).status_code == 404
    assert cliente.post("/acciones/abrir", json={"tipos": "x"}, headers=yo).status_code == 422
    reloj.t += timedelta(hours=3)  # el trabajo terminó mientras nadie miraba
    datos = cliente.get("/estado", headers=yo).json()
    assert datos["jugador"]["respeto"] > 0


def test_organizacion_unica(mundo):
    cliente, _, repo = mundo
    a, b = entrar(cliente, repo), entrar(cliente, repo)
    r = cliente.post("/organizacion", json={"nombre": "Los Paz", "emblema": EMBLEMA}, headers=a)
    assert r.status_code == 200 and r.json()["jugador"]["nombre"] == "Los Paz"
    r = cliente.post("/organizacion", json={"nombre": "los paz", "emblema": EMBLEMA}, headers=b)
    assert r.status_code == 400
    r = cliente.post("/organizacion/cambio", json={"nombre": "Los de la Boya"}, headers=a)
    assert r.json()["jugador"]["nombre_anterior"] == "Los Paz"


def test_horario_y_temporada(mundo):
    cliente, reloj, repo = mundo
    yo = entrar(cliente, repo)
    reloj.t = INICIO + timedelta(hours=13)  # 23:00
    assert cliente.get("/estado", headers=yo).status_code == 503
    reloj.t = INICIO + timedelta(days=P["temporada"]["dias"], hours=1)
    assert cliente.get("/estado", headers=yo).status_code == 403


def test_invitacion_usada(mundo):
    cliente, _, repo = mundo
    codigo, = repo.crear_invitaciones(1)
    assert cliente.post("/ingresar", json={"codigo": codigo}).status_code == 200
    assert cliente.post("/ingresar", json={"codigo": codigo}).status_code == 400
