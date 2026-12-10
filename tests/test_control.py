"""Panel de control local: configuración, protecciones y proceso del servidor."""

import pytest
from fastapi.testclient import TestClient

from blot.control.app import crear_app
from blot.control.proceso import Configuracion, Control

PANEL = {"X-Blot-Panel": "1"}


@pytest.fixture
def ctl(tmp_path):
    return Control(tmp_path)


@pytest.fixture
def cliente(ctl):
    return TestClient(crear_app(ctl))


def test_la_configuracion_se_crea_y_se_guarda(ctl, tmp_path):
    c = ctl.config()
    assert c.puerto == 8000 and len(c.admin_token) > 20
    assert (tmp_path / "control.json").exists()
    ctl.cambiar({"puerto": 8123, "respetar_horario": False})
    otra = Control(tmp_path).config()
    assert otra.puerto == 8123 and not otra.respetar_horario
    assert otra.admin_token == c.admin_token  # la clave no cambia


def test_la_configuracion_se_valida(ctl):
    with pytest.raises(ValueError):
        ctl.cambiar({"puerto": 80})
    with pytest.raises(ValueError):
        ctl.cambiar({"inicio": "2027-01-04T10:00"})  # sin zona horaria
    with pytest.raises(ValueError):
        ctl.cambiar({"no_existe": 1})
    ctl.cambiar({"admin_token": "otra"})  # se ignora: la clave no se cambia desde afuera
    assert ctl.config().admin_token != "otra"


def test_el_entorno_del_servidor():
    c = Configuracion(base="sqlite:///x.db", inicio="2027-01-04T10:00-03:00",
                      respetar_horario=False, ia_al_iniciar=False, admin_token="clave")
    env = c.entorno()
    assert env["BLOT_DB"] == "sqlite:///x.db" and env["BLOT_ADMIN_TOKEN"] == "clave"
    assert env["BLOT_HORARIO"] == "0" and env["BLOT_IA"] == "0"
    assert env["BLOT_INICIO"] == "2027-01-04T10:00-03:00"
    assert "BLOT_INICIO" not in Configuracion(inicio=None).entorno()


def test_un_pid_muerto_cuenta_como_apagado(ctl):
    ctl.archivo_pid.write_text("999999")
    assert ctl.estado()["estado"] == "apagado"
    assert not ctl.archivo_pid.exists()


def test_el_panel_no_muestra_la_clave(cliente):
    datos = cliente.get("/api/control").json()
    assert datos["servidor"]["estado"] == "apagado"
    assert "admin_token" not in datos["config"]


def test_las_ordenes_piden_la_cabecera_del_panel(cliente):
    # Un formulario de otra página no puede mandar cabeceras propias.
    assert cliente.post("/api/servidor/detener").status_code == 403
    assert cliente.put("/api/control/config", json={"puerto": 8200}).status_code == 403
    r = cliente.put("/api/control/config", json={"puerto": 8200}, headers=PANEL)
    assert r.status_code == 200 and r.json()["config"]["puerto"] == 8200


def test_solo_desde_esta_pc(cliente):
    r = cliente.get("/api/control", headers={"Host": "blot.ejemplo.com"})
    assert r.status_code == 403


def test_con_el_servidor_apagado(cliente):
    assert cliente.post("/api/servidor/detener", headers=PANEL).status_code == 409
    assert cliente.get("/api/admin/resumen").status_code == 409
    assert cliente.get("/api/servidor/log").json() == []


def test_la_pagina(cliente):
    r = cliente.get("/")
    assert r.status_code == 200 and "Panel de control" in r.text
    assert "/fuentes/fuentes.css" in r.text
    assert cliente.get("/fuentes/bebas-neue-400.woff2").content[:4] == b"wOF2"


FALSO_CLOUDFLARED = """
import sys, time
print("INF Requesting new quick Tunnel on trycloudflare.com...", flush=True)
print("INF |  https://pique-rojo-del-dique.trycloudflare.com  |", flush=True)
time.sleep(60)
"""


def test_el_tunel_se_abre_muestra_la_direccion_y_se_cierra(tmp_path, monkeypatch):
    import sys
    import time

    script = tmp_path / "cloudflared_falso.py"
    script.write_text(FALSO_CLOUDFLARED, encoding="utf-8")
    ctl = Control(tmp_path / "local", tunel=[sys.executable, str(script)])
    with pytest.raises(RuntimeError, match="encendé el servidor"):
        ctl.abrir_tunel()
    monkeypatch.setattr(Control, "pid", lambda self: 1234)  # como si el servidor estuviera encendido
    assert ctl.tunel()["estado"] == "cerrado"
    ctl.abrir_tunel()
    try:
        for _ in range(50):
            if ctl.tunel()["estado"] == "abierto":
                break
            time.sleep(0.1)
        assert ctl.tunel() == {"estado": "abierto", "url": "https://pique-rojo-del-dique.trycloudflare.com"}
        with pytest.raises(RuntimeError, match="ya está abierto"):
            ctl.abrir_tunel()
    finally:
        ctl.cerrar_tunel()
    assert ctl.tunel()["estado"] == "cerrado"


def test_sin_cloudflared_lo_dice(tmp_path, monkeypatch):
    import blot.control.proceso as proceso

    monkeypatch.setattr(proceso.shutil, "which", lambda _: None)
    monkeypatch.setattr(proceso, "CLOUDFLARED", [])
    ctl = Control(tmp_path)
    assert ctl.tunel() == {"estado": "sin_instalar", "url": None}
    with pytest.raises(RuntimeError, match="instalar cloudflared"):
        ctl.abrir_tunel()
