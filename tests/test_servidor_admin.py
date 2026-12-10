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
    reloj.t = max(reloj.t, repo.proxima_de(i))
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


def test_ficha_del_jugador_con_lo_que_hizo(panel):
    cliente, _, repo, _ = panel
    yo = entrar(cliente, repo)
    mi_id = cliente.get("/estado", headers=yo).json()["jugador"]["id"]
    cliente.post("/acciones/comprar", json={"articulo": "pistola"}, headers=yo)
    cliente.post("/acciones/encolar", json={"trabajo": "robar_muelle"}, headers=yo)
    cliente.post("/acciones/mejorar_cuartel", headers=yo)  # no alcanza: queda como rechazo
    f = cliente.get(f"/admin/jugadores/{mi_id}", headers=CLAVE).json()
    assert f["inventario"]["pistola"] == 1
    assert f["trabajos"][0]["nombre"] == "robar_muelle" and f["trabajos"][0]["en_curso"]
    assert f["energia_maxima"] and f["banda"][0]["arma"] == "navaja"
    textos = [e["texto"] for e in f["eventos"]]
    precio = P["armas"]["catalogo"]["pistola"]["precio"]
    assert any("+1 pistola" in t and f"sucio −${precio:,}".replace(",", ".") in t for t in textos)
    assert any("encoló robar_muelle" in t for t in textos)
    assert f["eventos"][0]["tipo"] == "rechazo"
    assert cliente.get("/admin/jugadores/nadie", headers=CLAVE).status_code == 404


def test_la_sesion_de_la_ia_queda_explicada(panel):
    cliente, reloj, repo, _ = panel
    i, = ia.poblar(repo, 1, INICIO, random.Random(1), P)
    reloj.t = max(reloj.t, repo.proxima_de(i))
    cliente.post("/admin/ia/turno", headers=CLAVE)
    evento = next(e for e in cliente.get(f"/admin/jugadores/{i}", headers=CLAVE).json()["eventos"]
                  if e["tipo"] == "ia")
    assert "encoló" in evento["texto"] and evento["datos"]["antes"]["sucio"] > evento["datos"]["despues"]["sucio"]


def test_eventos_exportados_en_csv(panel):
    cliente, _, repo, _ = panel
    entrar(cliente, repo)
    r = cliente.get("/admin/eventos/exportar", headers=CLAVE)
    assert r.headers["content-type"].startswith("text/csv")
    lineas = r.content.decode("utf-8-sig").splitlines()
    assert lineas[0].startswith("n,cuando,tipo") and "ingreso" in lineas[1]


def test_el_panel_sabe_desde_donde_juega_cada_uno(panel):
    cliente, _, repo, _ = panel
    yo = {**entrar(cliente, repo), "X-Blot-Plataforma": "celular",
          "User-Agent": "Mozilla/5.0 (Linux; Android 14) Mobile"}
    cliente.get("/estado", headers=yo)
    fila, = cliente.get("/admin/jugadores", headers=CLAVE).json()
    assert fila["plataforma"] == {"tipo": "celular", "sistema": "Android"}
    cliente.post("/acciones/encolar", json={"trabajo": "robar_muelle"}, headers=yo)
    ev = cliente.get(f"/admin/jugadores/{fila['id']}", headers=CLAVE).json()["eventos"][0]
    assert ev["datos"]["plataforma"] == "celular"


def test_reportes_y_aviso_desde_el_panel(panel):
    cliente, _, repo, _ = panel
    yo = entrar(cliente, repo)
    cliente.post("/reporte", json={"texto": "se cortó la pelea"}, headers=yo)
    cliente.post("/encuesta", json={"puntaje": 3}, headers=yo)
    assert [e["tipo"] for e in cliente.get("/admin/reportes", headers=CLAVE).json()] == ["encuesta", "reporte"]
    r = cliente.put("/admin/aviso", json={"texto": "  el ranking tarda en cargar "}, headers=CLAVE).json()
    assert r["texto"] == "el ranking tarda en cargar" and r["version"]
    assert cliente.get("/aviso").json() == r == cliente.get("/admin/aviso", headers=CLAVE).json()
