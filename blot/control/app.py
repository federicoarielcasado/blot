"""La API del panel y la página.

Solo escucha en 127.0.0.1. Además, para que una página cualquiera abierta en
el navegador no pueda apagar el servidor con un formulario escondido, las
órdenes (POST y PUT) piden una cabecera propia que un sitio ajeno no puede
mandar, y se rechaza todo pedido cuyo Host no sea esta PC.
"""

from __future__ import annotations

from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from blot.control.proceso import Control

PAGINA = Path(__file__).with_name("panel.html")
FUENTES = Path(__file__).resolve().parents[1] / "web" / "fuentes"  # las mismas del juego
HOSTS = ("127.0.0.1", "localhost")


def crear_app(control: Control | None = None) -> FastAPI:
    ctl = control or Control()
    app = FastAPI(title="Blot · panel de control", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def solo_esta_pc(request: Request, call_next):
        host = request.headers.get("host", "").rsplit(":", 1)[0].strip("[]")
        if host not in HOSTS and host != "testserver":
            return JSONResponse({"detail": "el panel solo se usa desde esta PC"}, status_code=403)
        if request.method in ("POST", "PUT", "DELETE") and request.headers.get("x-blot-panel") != "1":
            return JSONResponse({"detail": "falta la cabecera del panel"}, status_code=403)
        return await call_next(request)

    def error(e: Exception, codigo: int = 409) -> HTTPException:
        return HTTPException(codigo, str(e))

    app.mount("/fuentes", StaticFiles(directory=FUENTES), name="fuentes")

    @app.get("/")
    def pagina() -> FileResponse:
        return FileResponse(PAGINA, media_type="text/html; charset=utf-8")

    @app.get("/api/control")
    def estado() -> dict:
        c = ctl.config()
        datos = {k: v for k, v in c.__dict__.items() if k != "admin_token"}
        return {"servidor": ctl.estado(), "config": datos, "tunel": ctl.tunel()}

    @app.post("/api/tunel/abrir")
    def abrir_tunel() -> dict:
        try:
            return ctl.abrir_tunel()
        except RuntimeError as e:
            raise error(e) from None

    @app.post("/api/tunel/cerrar")
    def cerrar_tunel() -> dict:
        try:
            return ctl.cerrar_tunel()
        except RuntimeError as e:
            raise error(e) from None

    @app.put("/api/control/config")
    def config(cambios: dict) -> dict:
        try:
            ctl.cambiar(cambios)
        except RuntimeError as e:
            raise error(e) from None
        except (ValueError, TypeError) as e:
            raise error(e, 422) from None
        return estado()

    @app.post("/api/servidor/iniciar")
    def iniciar() -> dict:
        try:
            return ctl.iniciar()
        except RuntimeError as e:
            raise error(e) from None

    @app.post("/api/servidor/detener")
    def detener() -> dict:
        try:
            return ctl.detener()
        except RuntimeError as e:
            raise error(e) from None

    @app.post("/api/servidor/poblar")
    def poblar(datos: dict) -> dict:
        cantidad = int(datos.get("cantidad", 20))
        if not 1 <= cantidad <= 50:
            raise HTTPException(422, "entre 1 y 50 rivales")
        try:
            return {"salida": ctl.poblar(cantidad)}
        except RuntimeError as e:
            raise error(e) from None

    @app.get("/api/servidor/log")
    def log(lineas: int = 200) -> list[str]:
        return ctl.log(min(lineas, 2000))

    @app.api_route("/api/admin/{ruta:path}", methods=["GET", "POST", "PUT"])
    async def admin(ruta: str, request: Request) -> Response:
        """Pasa el pedido al servidor con la clave de administración."""
        if ctl.pid() is None:
            raise HTTPException(409, "el servidor está apagado")
        cuerpo = await request.body()
        try:
            r = ctl.admin(request.method, ruta, params=dict(request.query_params),
                          content=cuerpo or None)
        except httpx.HTTPError:
            raise HTTPException(502, "el servidor no responde") from None
        return Response(r.content, status_code=r.status_code,
                        media_type=r.headers.get("content-type", "application/json"))

    return app
