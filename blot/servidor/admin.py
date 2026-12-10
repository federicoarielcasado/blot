"""API de administración, para el panel de control de Fede.

Solo responde con la clave de administración (BLOT_ADMIN_TOKEN) y nunca a un
pedido que llegó por el túnel: el túnel agrega cabeceras con la IP de quien
pide, y esos pedidos se rechazan aunque traigan la clave. Si no hay clave
configurada, estas rutas no existen.
"""

from __future__ import annotations

import gzip
import json
import secrets
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from blot.reglas import temporada
from blot.reglas.economia import patrimonio
from blot.reglas.progresion import energia_maxima
from blot.reglas.tiempo import avanzar
from blot.servidor.monitor import Monitor
from blot.servidor.repositorio import Repositorio

# Cabeceras que agregan los túneles y los proxies: el pedido no viene de esta PC.
CABECERAS_DE_AFUERA = ("cf-connecting-ip", "x-forwarded-for", "x-real-ip", "forwarded")


class Interruptor(BaseModel):
    activo: bool


class Cantidad(BaseModel):
    cantidad: int


def respaldar(repo: Repositorio, carpeta: Path, ahora: datetime) -> Path:
    """Escribe toda la base en un JSON comprimido con la fecha en el nombre."""
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"blot-{ahora.strftime('%Y%m%d-%H%M%S')}.json.gz"
    with gzip.open(archivo, "wt", encoding="utf-8") as f:
        json.dump(repo.exportar(), f)
    return archivo


def montar(app: FastAPI, repo: Repositorio, cfg: Any, monitor: Monitor,
           turno_ia: Callable[[bool], int], hacer_respaldo: Callable[[], Path | None]) -> None:
    if not cfg.admin_token:
        return
    p = cfg.params

    def es_admin(request: Request, x_admin: str = Header(default="")) -> None:
        if any(h in request.headers for h in CABECERAS_DE_AFUERA):
            raise HTTPException(403, "la administración solo se usa desde la PC del servidor")
        if not secrets.compare_digest(x_admin, cfg.admin_token):
            raise HTTPException(401, "falta la clave de administración")

    r = APIRouter(prefix="/admin", dependencies=[Depends(es_admin)])

    def nombre(j) -> str:
        return j.nombre or "(sin organización)"

    @r.get("/resumen")
    def resumen() -> dict:
        ahora = cfg.reloj()
        todos = repo.todos()
        por_id = {j.id: j for j in todos}
        humanos = [j for j in todos if not j.es_ia]
        invitaciones = repo.invitaciones()
        temp = {}
        if cfg.inicio is not None:
            temp = {"inicio": cfg.inicio.isoformat(),
                    "dia": temporada.dia(cfg.inicio, ahora, params=p),
                    "estado": temporada.estado(cfg.inicio, ahora, params=p),
                    "cierre": temporada.fin(cfg.inicio, params=p).isoformat()}
        return {
            "ahora": ahora.isoformat(),
            "encendido_desde": monitor.inicio.isoformat(),
            "mantenimiento": app.state.mantenimiento,
            "ia_activa": app.state.ia_activa,
            "horario": {"respetar": cfg.respetar_horario,
                        "abierto": temporada.servidor_abierto(ahora, params=p),
                        "horas": p["temporada"]["horario_servidor"]},
            "temporada": temp,
            "jugadores": {"humanos": len(humanos), "ia": len(todos) - len(humanos),
                          "con_organizacion": sum(1 for j in humanos if j.nombre)},
            "activos": [{"id": i, "nombre": nombre(por_id[i])}
                        for i in monitor.activos(ahora) if i in por_id],
            "peleas": [{"atacante": nombre(por_id[pg.atacante]), "defensor": nombre(por_id[pg.defensor]),
                        "rondas": len(pg.pelea.rondas), "ultima": pg.ultima.isoformat()}
                       for pg in repo.peleas_en_curso()],
            "agenda_ia": [{"id": i, "nombre": nombre(por_id[i]), "cuando": t.isoformat()}
                          for i, t in repo.agenda()[:8] if i in por_id],
            "invitaciones": {"total": len(invitaciones),
                             "usadas": sum(1 for i in invitaciones if i["jugador"])},
            "respaldo": app.state.ultimo_respaldo,
            "pedidos_por_minuto": monitor.por_minuto(ahora),
        }

    @r.get("/jugadores")
    def jugadores() -> list[dict]:
        ahora = cfg.reloj()
        filas = []
        for j in repo.todos():
            j = avanzar(j, ahora, params=p)
            visto = monitor.vistos.get(j.id)
            filas.append({
                "id": j.id, "nombre": nombre(j), "es_ia": j.es_ia, "nivel": j.nivel,
                "respeto": j.respeto, "patrimonio": patrimonio(j, params=p),
                "poderio": round(j.poderio, 1), "sucio": j.sucio, "limpio": j.limpio,
                "energia": round(j.energia), "energia_maxima": energia_maxima(j, p),
                "salud": round(j.salud), "banda": 1 + len(j.secuaces), "cuartel": j.cuartel,
                "negocios": {t: n.nivel for t in ("deposito", "punto_de_venta", "lavadero")
                             if (n := j.negocio(t)) is not None},
                "trabajos": len(j.trabajos), "peleas": dict(j.peleas),
                "visto": visto.isoformat() if visto else None,
            })
        return sorted(filas, key=lambda f: -f["patrimonio"])

    @r.get("/metricas")
    def metricas() -> dict:
        return monitor.metricas(cfg.reloj())

    @r.get("/eventos")
    def eventos(desde: int = 0) -> list[dict]:
        return monitor.eventos_desde(desde)

    @r.get("/errores")
    def errores() -> list[dict]:
        return list(monitor.errores)

    @r.post("/mantenimiento")
    def mantenimiento(datos: Interruptor) -> dict:
        app.state.mantenimiento = datos.activo
        monitor.evento(cfg.reloj(), "control",
                       "mantenimiento activado" if datos.activo else "mantenimiento desactivado")
        return {"mantenimiento": datos.activo}

    @r.post("/ia")
    def pausar_ia(datos: Interruptor) -> dict:
        app.state.ia_activa = datos.activo
        monitor.evento(cfg.reloj(), "control", "IA reanudada" if datos.activo else "IA en pausa")
        return {"ia_activa": datos.activo}

    @r.post("/ia/turno")
    def turno() -> dict:
        """Juega ya las sesiones de la IA que tocaban, aunque esté en pausa."""
        return {"sesiones": turno_ia(True)}

    @r.get("/invitaciones")
    def ver_invitaciones() -> list[dict]:
        return repo.invitaciones()

    @r.post("/invitaciones")
    def crear_invitaciones(datos: Cantidad) -> list[str]:
        if not 1 <= datos.cantidad <= 100:
            raise HTTPException(422, "entre 1 y 100 invitaciones por vez")
        codigos = repo.crear_invitaciones(datos.cantidad)
        monitor.evento(cfg.reloj(), "control", f"{datos.cantidad} invitaciones nuevas")
        return codigos

    @r.post("/respaldo")
    def respaldo() -> dict:
        archivo = hacer_respaldo()
        if archivo is None:
            raise HTTPException(409, "no hay carpeta de respaldos configurada")
        return {"archivo": str(archivo)}

    @r.post("/apagar")
    def apagar() -> dict:
        """Apaga el servidor ordenadamente: termina los pedidos en curso y sale."""
        servidor = getattr(app.state, "uvicorn", None)
        if servidor is None:
            raise HTTPException(409, "este servidor no se puede apagar desde acá")
        monitor.evento(cfg.reloj(), "control", "apagando el servidor")
        servidor.should_exit = True
        return {"apagando": True}

    app.include_router(r)
