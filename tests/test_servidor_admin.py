import random
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from blot.servidor import ia
from blot.servidor.app import Config, crear_app
from test_servidor import INICIO, P, Reloj, entrar

CLAVE = {"X-Admin": "clave-de-prueba"}


@pytest.fixture
def panel(tmp_path):
    reloj = Reloj(INICIO + timedelta(hours=1))
    app = crear_app(Config(inicio=INICIO, reloj=reloj, params=P, ia_cada=None,
                           admin_token="clave-de-prueba", respaldos=tmp_path))
    return TestClient(app), reloj, app.state.repo, tmp_path


def test_sin_clave_o_desde_el_tunel_no_hay_admin(panel):
    cliente, *_ = panel
    assert cliente.get("/admin/resumen").status_code == 401
    assert cliente.get("/admin/resumen", headers={"X-Admin": "otra"}).status_code == 401
    tunel = {**CLAVE, "CF-Connecting-IP": "200.1.2.3"}
    assert cliente.get("/admin/resumen", headers=tunel).status_code == 403
    assert cliente.get("/admin/resumen", headers=CLAVE).status_code == 200


def test_sin_clave_configurada_las_rutas_no_existen():
    app = crear_app(Config(params=P, ia_cada=None))
    assert TestClient(app).get("/admin/resumen", headers=CLAVE).status_code == 404


def test_resumen_jugadores_metricas_y_eventos(panel):
    cliente, _, repo, _ = panel
    yo = entrar(cliente, repo)
    cliente.post("/acciones/encolar", json={"trabajo": "robar_muelle"}, headers=yo)
    cliente.post("/acciones/abrir", json={"tipo": "nada"}, headers=yo)
    r = cliente.get("/admin/resumen", headers=CLAVE).json()
    assert r["jugadores"]["humanos"] == 1 and len(r["activos"]) == 1
    assert r["temporada"]["dia"] == 1 and r["invitaciones"] == {"total": 1, "usadas": 1}
    fila, = cliente.get("/admin/jugadores", headers=CLAVE).json()
    assert fila["trabajos"] == 1 and fila["patrimonio"] > 0
    m = cliente.get("/admin/metricas", headers=CLAVE).json()
    assert m["rutas"]["POST /acciones/{accion}"]["pedidos"] == 2
    assert m["rutas"]["POST /acciones/{accion}"]["rechazos"] == 1
    tipos = [e["tipo"] for e in cliente.get("/admin/eventos", headers=CLAVE).json()]
    assert tipos[:2] == ["ingreso", "accion"]
    ultimo = cliente.get("/admin/eventos", headers=CLAVE).json()[-1]["n"]
    assert cliente.get(f"/admin/eventos?desde={ultimo}", headers=CLAVE).json() == []


def test_mantenimiento_cierra_a_los_jugadores(panel):
    cliente, _, repo, _ = panel
    yo = entrar(cliente, repo)
    cliente.post("/admin/mantenimiento", json={"activo": True}, headers=CLAVE)
    r = cliente.get("/estado", headers=yo)
    assert r.status_code == 503 and "mantenimiento" in r.json()["detail"]
    cliente.post("/admin/mantenimiento", json={"activo": False}, headers=CLAVE)
    assert cliente.get("/estado", headers=yo).status_code == 200


def test_ia_en_pausa_y_turno_forzado(panel):
    cliente, reloj, repo, _ = panel
    i, = ia.poblar(repo, 1, INICIO, random.Random(1), P)
    reloj.t = repo.proxima_de(i)
    cliente.post("/admin/ia", json={"activo": False}, headers=CLAVE)
    assert cliente.app.state.turno_ia() == 0
    assert cliente.post("/admin/ia/turno", headers=CLAVE).json() == {"sesiones": 1}
    assert any(e["tipo"] == "ia" for e in cliente.get("/admin/eventos", headers=CLAVE).json())


def test_invitaciones_y_respaldo(panel):
    cliente, _, _, carpeta = panel
    codigos = cliente.post("/admin/invitaciones", json={"cantidad": 3}, headers=CLAVE).json()
    assert len(codigos) == 3
    assert len(cliente.get("/admin/invitaciones", headers=CLAVE).json()) == 3
    archivo = cliente.post("/admin/respaldo", headers=CLAVE).json()["archivo"]
    assert archivo.endswith(".json.gz") and list(carpeta.iterdir())
    assert cliente.get("/admin/resumen", headers=CLAVE).json()["respaldo"]["archivo"]


def test_apagar_sin_uvicorn(panel):
    cliente, *_ = panel
    assert cliente.post("/admin/apagar", headers=CLAVE).status_code == 409
