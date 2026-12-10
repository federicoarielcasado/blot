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


def test_codigo_inexistente(mundo):
    cliente, _, repo = mundo
    r = cliente.post("/ingresar", json={"codigo": "NOPE"})
    assert r.status_code == 400 and "no existe" in r.json()["detail"]
    assert len(repo.ids()) == 0


def test_el_mismo_codigo_sirve_en_otro_dispositivo(mundo):
    cliente, _, repo = mundo
    codigo, = repo.crear_invitaciones(1)
    pc = cliente.post("/ingresar", json={"codigo": codigo}).json()
    celu = cliente.post("/ingresar", json={"codigo": codigo.lower()}).json()
    assert pc["nuevo"] and not celu["nuevo"] and pc["id"] == celu["id"]
    assert pc["token"] != celu["token"]
    for token in (pc["token"], celu["token"]):
        r = cliente.get("/estado", headers={"Authorization": f"Bearer {token}"})
        assert r.json()["jugador"]["id"] == pc["id"]


def test_demasiados_codigos_equivocados(mundo):
    cliente, _, repo = mundo
    for _ in range(P["servidor"]["intentos_ingreso"]):
        assert cliente.post("/ingresar", json={"codigo": "NOPE"}).status_code == 400
    codigo, = repo.crear_invitaciones(1)
    assert cliente.post("/ingresar", json={"codigo": codigo}).status_code == 429


def test_sirve_la_aplicacion_el_arte_y_el_catalogo(mundo):
    cliente, _, _ = mundo
    r = cliente.get("/")
    assert r.status_code == 200 and '<script type="module" src="js/app.js">' in r.text
    assert cliente.get("/js/app.js").headers["cache-control"] == "no-cache"  # nunca una versión vieja
    assert cliente.get("/arte/ilus/trabajos/robar_muelle.webp").status_code == 200
    catalogo = cliente.get("/catalogo").json()
    assert catalogo["trabajos"]["catalogo"]["robar_muelle"]["nivel"] == 1
    assert "ia" not in catalogo  # lo de la IA no se muestra
    assert cliente.get("/acciones/nada").status_code in (404, 405)  # la API sigue teniendo prioridad


def test_las_fuentes_salen_del_propio_servidor(mundo):
    cliente, _, _ = mundo
    pagina = cliente.get("/").text
    assert "googleapis" not in pagina and "fuentes/fuentes.css" in pagina
    css = cliente.get("/fuentes/fuentes.css")
    assert css.status_code == 200 and "Bebas Neue" in css.text and "Special Elite" in css.text
    fuente = cliente.get("/fuentes/barlow-400.woff2")
    assert fuente.status_code == 200 and fuente.content[:4] == b"wOF2"
    assert "max-age" in fuente.headers["cache-control"]  # no cambian: se guardan una semana


def test_bienvenida_guiada_paso_a_paso(mundo):
    cliente, reloj, repo = mundo
    a = entrar(cliente, repo)
    seguir = lambda: cliente.post("/acciones/bienvenida_seguir", headers=a)  # noqa: E731
    assert cliente.get("/estado", headers=a).json()["bienvenida"]["paso"] == "llegada"
    assert seguir().json()["bienvenida"]["paso"] == "organizacion"
    r = seguir()
    assert r.status_code == 400 and "fundar" in r.json()["detail"]
    cliente.post("/organizacion", json={"nombre": "Los Paz", "emblema": EMBLEMA}, headers=a)
    assert seguir().json()["bienvenida"]["paso"] == "primer_trabajo"
    r = cliente.post("/acciones/primer_trabajo", headers=a).json()
    assert r["jugador"]["trabajos"][0]["acelerado"]
    reloj.t += timedelta(minutes=2)
    assert seguir().json()["bienvenida"] == {"paso": "cadena", "numero": 4, "total": 8,
                                            "falta": "falta abrir el punto de venta"}
    assert cliente.post("/acciones/bienvenida_saltar", headers=a).json()["bienvenida"] is None


def test_reportar_guarda_la_pantalla_y_el_estado(mundo):
    cliente, _, repo = mundo
    a = entrar(cliente, repo)
    r = cliente.post("/reporte", json={"texto": "no carga el mercado", "pantalla": "mercado",
                                       "contexto": "Mercado ..."}, headers=a)
    assert r.status_code == 200
    ev, = repo.eventos(tipos=("reporte",))
    assert ev["texto"] == "no carga el mercado" and ev["datos"]["pantalla"] == "mercado"
    assert ev["datos"]["estado"]["sucio"] == P["jugador"]["kit_efectivo_sucio"]
    assert cliente.post("/reporte", json={"texto": ""}, headers=a).status_code == 422


def test_encuesta_una_sola_vez_y_aviso(mundo):
    cliente, _, repo = mundo
    a = entrar(cliente, repo)
    assert cliente.post("/encuesta", json={"puntaje": 4, "gusto": "las peleas"}, headers=a).status_code == 200
    assert cliente.post("/encuesta", json={"puntaje": 5}, headers=a).status_code == 409
    assert cliente.post("/encuesta", json={"puntaje": 9}, headers=a).status_code == 422
    assert cliente.get("/aviso").json()["texto"] == ""
    repo.fijar_ajuste("aviso", {"texto": "el lavadero muestra mal la caja", "version": "1"})
    repo.fijar_ajuste("aviso", {"texto": "ya está arreglado", "version": "2"})
    assert cliente.get("/aviso").json() == {"texto": "ya está arreglado", "version": "2"}
