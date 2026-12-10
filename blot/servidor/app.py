"""La API del MVP.

Cada pedido identifica al jugador por su token, bloquea su fila, aplica la
regla con el `ahora` del servidor y guarda el estado nuevo. El cliente nunca
manda el estado: solo pide acciones. Así el servidor es autoritativo desde el
primer día, como pide el diseño.
"""

from __future__ import annotations

import random
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from blot.reglas import temporada
from blot.reglas.banda import renovar_candidatos
from blot.reglas.estado import AccionInvalida, Emblema, nuevo_jugador
from blot.reglas.organizacion import cambiar_identidad, fundar
from blot.reglas.parametros import cargar
from blot.servidor.acciones import AccionDesconocida, ArgumentosInvalidos, ejecutar, vista
from blot.servidor.repositorio import Repositorio


def _ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Config:
    url: str = "sqlite://"
    inicio: datetime | None = None          # apertura del día 1; None: la temporada ya arrancó
    params: dict = field(default_factory=cargar)
    respetar_horario: bool = True           # de 10 a 22; los tests lo apagan
    reloj: Callable[[], datetime] = _ahora_utc
    rng: Callable[[], random.Random] = random.SystemRandom


class Ingreso(BaseModel):
    codigo: str


class EmblemaIn(BaseModel):
    marco: str
    color: str
    estilo: str
    simbolo: str | None = None
    iniciales: str | None = None

    def emblema(self) -> Emblema:
        return Emblema(**self.model_dump())


class Organizacion(BaseModel):
    nombre: str
    emblema: EmblemaIn


class CambioIdentidad(BaseModel):
    nombre: str | None = None
    emblema: EmblemaIn | None = None


def crear_app(config: Config | None = None) -> FastAPI:
    cfg = config or Config()
    p = cfg.params
    repo = Repositorio(cfg.url)
    repo.crear_tablas()
    app = FastAPI(title="Blot")
    app.state.repo = repo
    app.state.config = cfg

    @app.exception_handler(AccionInvalida)
    async def _accion_invalida(_: Request, e: AccionInvalida) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(e)})

    def ahora_abierto() -> datetime:
        """El momento del pedido; falla si el servidor está cerrado o la temporada terminó."""
        ahora = cfg.reloj()
        if cfg.respetar_horario and not temporada.servidor_abierto(ahora, params=p):
            abre, cierra = p["temporada"]["horario_servidor"]
            raise HTTPException(503, f"el servidor abre de {abre} a {cierra}")
        if cfg.inicio is not None:
            estado = temporada.estado(cfg.inicio, ahora, params=p)
            if estado == "cerrada":
                raise HTTPException(403, "la temporada terminó")
            if estado == "por_empezar":
                raise HTTPException(403, "la temporada todavía no empezó")
        return ahora

    def jugador_id(authorization: str = Header(default="")) -> str:
        token = authorization.removeprefix("Bearer ").strip()
        id = repo.id_por_token(token) if token else None
        if id is None:
            raise HTTPException(401, "falta iniciar sesión")
        return id

    def ocupados(propio: str) -> tuple[set[str], set[Emblema]]:
        otros = [o for o in repo.todos() if o.id != propio]
        return {o.nombre for o in otros if o.nombre}, {o.emblema for o in otros if o.emblema}

    def temporada_vista(ahora: datetime) -> dict[str, Any]:
        if cfg.inicio is None:
            return {}
        return {
            "dia": temporada.dia(cfg.inicio, ahora, params=p),
            "estado": temporada.estado(cfg.inicio, ahora, params=p),
            "cierre": temporada.fin(cfg.inicio, params=p).isoformat(),
            "aviso_mitad": temporada.toca_aviso_mitad(cfg.inicio, ahora, params=p),
        }

    @app.get("/salud")
    def salud() -> dict:
        return {"ok": True}

    @app.post("/ingresar")
    def ingresar(datos: Ingreso, ahora: datetime = Depends(ahora_abierto)) -> dict:
        """Canjea una invitación: crea al jugador y devuelve su token."""
        j = nuevo_jugador(ahora, id=secrets.token_hex(6), params=p)
        token = repo.canjear(datos.codigo, j, ahora)
        return {"token": token, "id": j.id}

    @app.get("/estado")
    def estado(id: str = Depends(jugador_id), ahora: datetime = Depends(ahora_abierto)) -> dict:
        """El jugador al día. Al entrar se sortean los candidatos del día."""
        with repo.bloquear(id) as lote:
            j = renovar_candidatos(lote[id], ahora, cfg.rng(), params=p)
            lote.guardar(j)
        return {**vista(j, ahora, p), "temporada": temporada_vista(ahora)}

    @app.post("/organizacion")
    def organizacion(datos: Organizacion, id: str = Depends(jugador_id),
                     ahora: datetime = Depends(ahora_abierto)) -> dict:
        nombres, emblemas = ocupados(id)
        with repo.bloquear(id) as lote:
            j = fundar(lote[id], datos.nombre, datos.emblema.emblema(), ahora,
                       nombres_ocupados=nombres, emblemas_ocupados=emblemas, params=p)
            lote.guardar(j)
        return vista(j, ahora, p)

    @app.post("/organizacion/cambio")
    def cambio(datos: CambioIdentidad, id: str = Depends(jugador_id),
               ahora: datetime = Depends(ahora_abierto)) -> dict:
        nombres, emblemas = ocupados(id)
        with repo.bloquear(id) as lote:
            j = cambiar_identidad(
                lote[id], ahora, nombre=datos.nombre,
                emblema=datos.emblema.emblema() if datos.emblema else None,
                nombres_ocupados=nombres, emblemas_ocupados=emblemas, params=p)
            lote.guardar(j)
        return vista(j, ahora, p)

    @app.post("/acciones/{accion}")
    def accion(accion: str, args: dict[str, Any] | None = None, id: str = Depends(jugador_id),
               ahora: datetime = Depends(ahora_abierto)) -> dict:
        with repo.bloquear(id) as lote:
            try:
                j = ejecutar(lote[id], accion, args or {}, ahora, cfg.rng(), p)
            except AccionDesconocida:
                raise HTTPException(404, f"no existe la acción «{accion}»") from None
            except ArgumentosInvalidos as e:
                raise HTTPException(422, str(e)) from None
            lote.guardar(j)
        return vista(j, ahora, p)

    return app
