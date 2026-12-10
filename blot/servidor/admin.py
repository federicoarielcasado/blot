"""API de administración, para el panel de control de Fede.

Solo responde con la clave de administración (BLOT_ADMIN_TOKEN) y nunca a un
pedido que llegó por el túnel: el túnel agrega cabeceras con la IP de quien
pide, y esos pedidos se rechazan aunque traigan la clave. Si no hay clave
configurada, estas rutas no existen.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import secrets
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from blot.reglas import cola, temporada
from blot.reglas.banda import lugares
from blot.reglas.combate import es_novato
from blot.reglas.economia import patrimonio
from blot.reglas.estado import TIPOS_NEGOCIO
from blot.reglas.progresion import energia_maxima, respeto_acumulado
from blot.reglas.trabajos import imprevistos_visibles
from blot.reglas.tiempo import avanzar
from blot.servidor.monitor import Monitor
from blot.servidor.repositorio import Repositorio
from blot.servidor.serializacion import a_json

# Cabeceras que agregan los túneles y los proxies: el pedido no viene de esta PC.
CABECERAS_DE_AFUERA = ("cf-connecting-ip", "x-forwarded-for", "x-real-ip", "forwarded")


def iso(t: datetime | None) -> str | None:
    return t.isoformat() if t else None


class Aviso(BaseModel):
    texto: str = Field(default="", max_length=2000)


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
            "activos": [{"id": i, "nombre": nombre(por_id[i]), "plataforma": monitor.plataformas.get(i)}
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
                "plataforma": monitor.plataformas.get(j.id),
                "bienvenida": j.bienvenida,
            })
        return sorted(filas, key=lambda f: -f["patrimonio"])

    @r.get("/jugadores/{id}")
    def ficha(id: str) -> dict:
        """Todo lo de un jugador, al día, y su historial: para seguirlo y para calibrar."""
        ahora = cfg.reloj()
        try:
            j = avanzar(repo.leer(id), ahora, params=p)
        except KeyError:
            raise HTTPException(404, "no existe ese jugador") from None
        negocios = {}
        for t in TIPOS_NEGOCIO:
            n = j.negocio(t)
            if n is None:
                continue
            negocios[t] = {"nivel": n.nivel, "stock": round(n.stock, 1), "caja": round(n.caja),
                           "guardia": n.tiene_guardia, "guardia_hasta": iso(n.guardia_hasta),
                           "guardia_arma": n.guardia_arma, "guardia_herido_hasta": iso(n.guardia_herido_hasta)}
        trabajos = []
        for t in j.trabajos:
            trabajos.append({
                "id": t.id, "nombre": t.nombre, "en_curso": t.inicio is not None,
                "inicio": iso(t.inicio), "fin": iso(t.fin) if t.inicio else None,
                "miembros": list(t.miembros),
                "imprevistos": [f"{x.tipo}: {x.opcion} ({'bien' if x.salio_bien else 'mal'})" for x in t.resueltos],
            })
        return {
            "id": j.id, "nombre": nombre(j), "nombre_anterior": j.nombre_anterior, "es_ia": j.es_ia,
            "emblema": a_json(j.emblema), "retrato": j.retrato, "creado": iso(j.creado),
            "protegido": es_novato(j, ahora, p), "marcado_hasta": iso(j.marca_hasta),
            "nivel": j.nivel, "respeto": j.respeto,
            "respeto_siguiente": respeto_acumulado(j.nivel + 1, p),
            "patrimonio": patrimonio(j, params=p), "poderio": round(j.poderio, 1),
            "sucio": j.sucio, "limpio": j.limpio,
            "energia": round(j.energia, 1), "energia_maxima": energia_maxima(j, p),
            "reserva_energia": j.reserva_energia,
            "salud": round(j.salud, 1), "salud_maxima": p["salud"]["maximo"],
            "cuartel": j.cuartel, "lugares_secuaces": lugares(j, p), "lugares_cola": cola.lugares_cola(j, p),
            "negocios": negocios,
            "banda": [{"id": 0, "nombre": "el jefe", "arma": j.equipo.get(0), "herido_hasta": None}] + [
                {"id": s_.id, "nombre": s_.nombre or f"secuaz {s_.id}", "arma": j.equipo.get(s_.id),
                 "herido_hasta": iso(s_.herido_hasta) if s_.herido(ahora) else None} for s_ in j.secuaces],
            "inventario": dict(sorted(j.inventario.items())),
            "trabajos": trabajos,
            "imprevistos": a_json(imprevistos_visibles(j, ahora, params=p)),
            "maestria": {t: {"veces": v, "escalon": cola.escalon(j, t, p)} for t, v in sorted(j.maestria.items())},
            "defensa": [f"{x.condicion} → {x.accion}" for x in j.defensa],
            "peleas": dict(j.peleas),
            "historial_24h": a_json(j.historial),
            "candidatos": a_json(j.candidatos),
            "visto": iso(monitor.vistos.get(j.id)),
            "plataforma": monitor.plataformas.get(j.id),
            "bienvenida": j.bienvenida,
            "eventos": repo.eventos(jugador=id, limite=300),
        }

    @r.get("/eventos/exportar")
    def exportar_eventos() -> Response:
        """Todos los eventos en CSV, para analizarlos en una planilla."""
        salida = io.StringIO()
        w = csv.writer(salida)
        w.writerow(["n", "cuando", "tipo", "jugador", "organizacion", "rival", "texto", "datos"])
        nombres = {j.id: j.nombre for j in repo.todos()}
        for e in reversed(repo.eventos(limite=None)):
            w.writerow([e["n"], e["cuando"], e["tipo"], e["jugador"] or "", nombres.get(e["jugador"], ""),
                        e["rival"] or "", e["texto"], json.dumps(e["datos"], ensure_ascii=False) if e["datos"] else ""])
        return Response(salida.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": "attachment; filename=blot-eventos.csv"})

    @r.get("/metricas")
    def metricas() -> dict:
        return monitor.metricas(cfg.reloj())

    @r.get("/eventos")
    def eventos(desde: int = 0) -> list[dict]:
        return monitor.eventos_desde(desde)

    @r.get("/errores")
    def errores() -> list[dict]:
        return list(monitor.errores)

    @r.get("/reportes")
    def reportes() -> list[dict]:
        """Lo que mandaron los testers: reportes y encuestas, del más nuevo al más viejo."""
        return repo.eventos(tipos=("reporte", "encuesta"), limite=500)

    @r.get("/aviso")
    def ver_aviso() -> dict:
        return repo.ajuste("aviso", {"texto": "", "version": ""})

    @r.put("/aviso")
    def fijar_aviso(datos: Aviso) -> dict:
        valor = {"texto": datos.texto.strip(), "version": cfg.reloj().isoformat()}
        repo.fijar_ajuste("aviso", valor)
        monitor.evento(cfg.reloj(), "control", "aviso de problemas conocidos actualizado"
                       if valor["texto"] else "aviso de problemas conocidos borrado")
        return valor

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
