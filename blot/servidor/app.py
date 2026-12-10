"""La API del MVP.

Cada pedido identifica al jugador por su token, bloquea su fila, aplica la
regla con el `ahora` del servidor y guarda el estado nuevo. El cliente nunca
manda el estado: solo pide acciones. Así el servidor es autoritativo desde el
primer día, como pide el diseño.
"""

from __future__ import annotations

import asyncio
import logging
import random
import secrets
import time
import traceback
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from blot.reglas import ranking, temporada
from blot.reglas.banda import renovar_candidatos
from blot.reglas.combate import es_venganza, iniciar, jugar_ronda
from blot.reglas.estado import AccionInvalida, Emblema, Jugador, nuevo_jugador
from blot.reglas.organizacion import cambiar_identidad, fundar
from blot.reglas.parametros import cargar
from blot.reglas.rivales import hora_de_sugeridos, sugeridos, ver_rival
from blot.reglas.tiempo import avanzar
from blot.servidor import admin, ia, pvp
from blot.servidor.admin import respaldar
from blot.servidor.cambios import describir, foto
from blot.servidor.plataforma import detectar
from blot.servidor.monitor import Monitor
from blot.servidor.acciones import AccionDesconocida, ArgumentosInvalidos, ejecutar, vista
from blot.servidor.repositorio import Lote, PeleaGuardada, Repositorio
from blot.servidor.serializacion import a_json, jugador_a_json


log = logging.getLogger("blot")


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
    ia_cada: float | None = 60.0            # segundos entre repasos de la agenda de la IA; None la apaga
    ia_activa: bool = True                  # se puede pausar desde el panel
    admin_token: str | None = None          # clave del panel de control; sin ella no hay /admin
    respaldos: Path | None = None           # carpeta del respaldo diario; None lo apaga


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


class Reporte(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)
    pantalla: str = Field(default="", max_length=64)
    contexto: str = Field(default="", max_length=4000)  # lo que se veía en la pantalla


class Encuesta(BaseModel):
    puntaje: int = Field(ge=1, le=5)
    gusto: str = Field(default="", max_length=2000)
    cambiaria: str = Field(default="", max_length=2000)
    volveria: bool | None = None


class Organizacion(BaseModel):
    nombre: str
    emblema: EmblemaIn
    retrato: str | None = None


class CambioIdentidad(BaseModel):
    nombre: str | None = None
    emblema: EmblemaIn | None = None


class Ataque(BaseModel):
    rival: str
    negocio: str | None = None
    enfoque: str = "frontal"


class RondaIn(BaseModel):
    accion: str               # «atacar» o «escapar»
    objeto: str | None = None  # venda o adrenalina al atacar; bomba de humo al escapar


class Archivos(StaticFiles):
    """Archivos estáticos con su política de caché.

    La app va con «no-cache»: el navegador pregunta en cada carga si cambió (y
    si no cambió no la vuelve a bajar), así nadie se queda con una versión vieja
    después de una actualización. El arte casi no cambia y se guarda un día.
    """

    def __init__(self, *args, cache: str, **kwargs):
        super().__init__(*args, **kwargs)
        self.cache = cache

    def file_response(self, *args, **kwargs):
        respuesta = super().file_response(*args, **kwargs)
        respuesta.headers["Cache-Control"] = self.cache
        return respuesta


RAIZ = Path(__file__).resolve().parents[2]
WEB = Path(__file__).resolve().parents[1] / "web"
ARTE = RAIZ / "docs" / "arte"


def crear_app(config: Config | None = None) -> FastAPI:
    cfg = config or Config()
    p = cfg.params
    repo = Repositorio(cfg.url)
    repo.crear_tablas()
    monitor = Monitor(cfg.reloj())
    fallidos: dict[str, deque] = {}  # dirección → momentos de códigos equivocados
    monitor.persistir = repo.agregar_evento

    def turno_ia(forzar: bool = False) -> int:
        """Juega las sesiones de la IA que tocan, si el servidor y la temporada están abiertos."""
        ahora = cfg.reloj()
        if not forzar:
            if not app.state.ia_activa or app.state.mantenimiento:
                return 0
            if cfg.respetar_horario and not temporada.servidor_abierto(ahora, params=p):
                return 0
            if cfg.inicio is not None and temporada.estado(cfg.inicio, ahora, params=p) != "en_curso":
                return 0
        jugadas = ia.correr(repo, ahora, cfg.rng(), p)
        for id, hizo in jugadas:
            monitor.evento(ahora, "ia", f"{id} jugó su sesión: " + ("; ".join(hizo["cambios"]) or "nada"),
                           jugador=id, datos=hizo)
            for a in hizo["ataques"]:
                que = f"golpe al {a['negocio']}" if a["negocio"] else "ataque"
                monitor.evento(ahora, "pelea", f"{id}: {que} a {a['rival']} → {a['final']} "
                               f"(${a['botin']:,})", jugador=id, rival=a["rival"], datos=a)
        return len(jugadas)

    def hacer_respaldo() -> Path | None:
        if cfg.respaldos is None:
            return None
        ahora = cfg.reloj()
        archivo = respaldar(repo, cfg.respaldos, ahora)
        app.state.ultimo_respaldo = {"cuando": ahora.isoformat(), "archivo": archivo.name}
        monitor.evento(ahora, "control", f"respaldo {archivo.name}")
        return archivo

    def respaldo_del_dia() -> None:
        """Un respaldo por día local, el primero que se puede."""
        if cfg.respaldos is None:
            return
        hoy = temporada.fecha_local(cfg.reloj(), p).isoformat()
        if app.state.dia_respaldo != hoy:
            hacer_respaldo()
            app.state.dia_respaldo = hoy

    async def bucle_ia() -> None:
        while True:
            for tarea, nombre in ((turno_ia, "un turno de la IA"), (respaldo_del_dia, "el respaldo")):
                try:
                    await asyncio.to_thread(tarea)
                except Exception:  # un error no apaga a la IA ni a los respaldos
                    log.exception("falló %s", nombre)
                    monitor.error(cfg.reloj(), nombre, traceback.format_exc())
            await asyncio.sleep(cfg.ia_cada)

    @asynccontextmanager
    async def ciclo(_: FastAPI):
        tarea = asyncio.create_task(bucle_ia()) if cfg.ia_cada else None
        yield
        if tarea is not None:
            tarea.cancel()

    app = FastAPI(title="Blot", lifespan=ciclo)
    app.state.turno_ia = turno_ia
    app.state.repo = repo
    app.state.config = cfg
    app.state.monitor = monitor
    app.state.mantenimiento = False
    app.state.ia_activa = cfg.ia_activa
    app.state.ultimo_respaldo = None
    app.state.dia_respaldo = None
    admin.montar(app, repo, cfg, monitor, turno_ia, hacer_respaldo)

    @app.middleware("http")
    async def medir(request: Request, call_next):
        """Tiempo, resultado y jugador de cada pedido, para el panel."""
        t0 = time.perf_counter()
        request.state.plataforma = detectar(request.headers.get("x-blot-plataforma"),
                                            request.headers.get("user-agent"))
        try:
            respuesta = await call_next(request)
        except Exception:
            monitor.error(cfg.reloj(), request.url.path, traceback.format_exc())
            raise
        ruta = request.scope.get("route")
        camino = getattr(ruta, "path", None)
        if camino is not None and not camino.startswith(("/admin", "/salud", "/catalogo")):
            monitor.pedido(f"{request.method} {camino}", respuesta.status_code,
                           (time.perf_counter() - t0) * 1000, cfg.reloj(),
                           getattr(request.state, "jugador", None), request.state.plataforma)
        return respuesta

    @app.exception_handler(AccionInvalida)
    async def _accion_invalida(_: Request, e: AccionInvalida) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(e)})

    def ahora_abierto() -> datetime:
        """El momento del pedido; falla si el servidor está cerrado o la temporada terminó."""
        ahora = cfg.reloj()
        if app.state.mantenimiento:
            raise HTTPException(503, "el servidor está en mantenimiento; volvé en un rato")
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

    def jugador_id(request: Request, authorization: str = Header(default="")) -> str:
        token = authorization.removeprefix("Bearer ").strip()
        id = repo.id_por_token(token) if token else None
        if id is None:
            raise HTTPException(401, "falta iniciar sesión")
        request.state.jugador = id
        return id

    def ocupados(propio: str) -> tuple[set[str], set[Emblema]]:
        otros = [o for o in repo.todos() if o.id != propio]
        return {o.nombre for o in otros if o.nombre}, {o.emblema for o in otros if o.emblema}

    @contextmanager
    def tomar(ahora: datetime, *ids: str) -> Iterator[tuple[Lote, dict[str, PeleaGuardada]]]:
        """Bloquea a los jugadores (y a sus rivales de pelea) y resuelve las peleas vencidas."""
        rivales = [r for i in ids if (r := repo.rival_en_pelea(i)) is not None]
        try:
            with repo.bloquear(*ids, *rivales) as lote:
                yield lote, pvp.al_dia(lote, ahora, cfg.rng(), p)
        except KeyError as e:
            raise HTTPException(404, f"no existe el jugador {e}") from None

    def libre(en_curso: dict[str, PeleaGuardada], id: str) -> None:
        if id in en_curso:
            raise HTTPException(409, "hay una pelea en curso: hasta que termine no se puede hacer otra cosa")

    def temporada_vista(ahora: datetime) -> dict[str, Any]:
        if cfg.inicio is None:
            return {}
        return {
            "dia": temporada.dia(cfg.inicio, ahora, params=p),
            "estado": temporada.estado(cfg.inicio, ahora, params=p),
            "cierre": temporada.fin(cfg.inicio, params=p).isoformat(),
            "aviso_mitad": temporada.toca_aviso_mitad(cfg.inicio, ahora, params=p),
        }

    def identidad(j: Jugador) -> dict[str, Any]:
        """Lo que todos ven de una organización."""
        return {"id": j.id, "nombre": j.nombre, "nombre_anterior": j.nombre_anterior,
                "emblema": a_json(j.emblema), "retrato": j.retrato, "es_ia": j.es_ia}

    @app.get("/salud")
    def salud() -> dict:
        return {"ok": True}

    @app.post("/ingresar")
    def ingresar(datos: Ingreso, request: Request, ahora: datetime = Depends(ahora_abierto)) -> dict:
        """Entra con el código de invitación y devuelve un token para este dispositivo.

        La primera vez crea al jugador. Después, el mismo código sirve para entrar
        desde otro dispositivo (la PC y el celular, por ejemplo).
        """
        # Contra quien prueba códigos al azar: un límite de errores por dirección y por hora.
        origen = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
        errores = fallidos.setdefault(origen, deque())
        while errores and ahora - errores[0] > timedelta(hours=1):
            errores.popleft()
        if len(errores) >= p["servidor"]["intentos_ingreso"]:
            raise HTTPException(429, "demasiados códigos equivocados; probá de nuevo en un rato")
        plat = request.state.plataforma
        desde = f"desde {plat['tipo']} ({plat['sistema']})"
        vuelta = repo.volver(datos.codigo, ahora)
        if vuelta is not None:
            token, id = vuelta
            monitor.evento(ahora, "ingreso", f"{id} entró {desde}", jugador=id, datos={"plataforma": plat})
            return {"token": token, "id": id, "nuevo": False}
        j = nuevo_jugador(ahora, id=secrets.token_hex(6), params=p)
        try:
            token = repo.canjear(datos.codigo, j, ahora)
        except AccionInvalida:
            errores.append(ahora)
            raise
        monitor.evento(ahora, "ingreso", f"entró un jugador nuevo ({j.id}) {desde}", jugador=j.id,
                       datos={"plataforma": plat})
        return {"token": token, "id": j.id, "nuevo": True}

    @app.get("/estado")
    def estado(id: str = Depends(jugador_id), ahora: datetime = Depends(ahora_abierto)) -> dict:
        """El jugador al día. Al entrar se sortean los candidatos del día."""
        with tomar(ahora, id) as (lote, en_curso):
            j = renovar_candidatos(lote[id], ahora, cfg.rng(), params=p)
            lote.guardar(j)
            pelea = pvp.vista_pelea(en_curso[id], id) if id in en_curso else None
        return {**vista(j, ahora, p), "temporada": temporada_vista(ahora), "pelea": pelea}

    @app.post("/organizacion")
    def organizacion(datos: Organizacion, id: str = Depends(jugador_id),
                     ahora: datetime = Depends(ahora_abierto)) -> dict:
        nombres, emblemas = ocupados(id)
        with tomar(ahora, id) as (lote, en_curso):
            j = fundar(lote[id], datos.nombre, datos.emblema.emblema(), ahora,
                       nombres_ocupados=nombres, emblemas_ocupados=emblemas,
                       retrato=datos.retrato, params=p)
            lote.guardar(j)
        monitor.evento(ahora, "organizacion", f"{id} fundó «{j.nombre}»", jugador=id)
        return vista(j, ahora, p)

    @app.post("/organizacion/cambio")
    def cambio(datos: CambioIdentidad, id: str = Depends(jugador_id),
               ahora: datetime = Depends(ahora_abierto)) -> dict:
        nombres, emblemas = ocupados(id)
        with tomar(ahora, id) as (lote, en_curso):
            libre(en_curso, id)  # nadie se cambia el nombre en medio de una pelea
            j = cambiar_identidad(
                lote[id], ahora, nombre=datos.nombre,
                emblema=datos.emblema.emblema() if datos.emblema else None,
                nombres_ocupados=nombres, emblemas_ocupados=emblemas, params=p)
            lote.guardar(j)
        return vista(j, ahora, p)

    @app.post("/acciones/{accion}")
    def accion(accion: str, request: Request, args: dict[str, Any] | None = None,
               id: str = Depends(jugador_id), ahora: datetime = Depends(ahora_abierto)) -> dict:
        plat = request.state.plataforma["tipo"]
        antes = None
        try:
            with tomar(ahora, id) as (lote, en_curso):
                libre(en_curso, id)
                antes = avanzar(lote[id], ahora, params=p)
                try:
                    j = ejecutar(lote[id], accion, args or {}, ahora, cfg.rng(), p)
                except AccionDesconocida:
                    raise HTTPException(404, f"no existe la acción «{accion}»") from None
                except ArgumentosInvalidos as e:
                    raise HTTPException(422, str(e)) from None
                lote.guardar(j)
        except AccionInvalida as e:
            # Lo que intentó y no pudo: muestra dónde se traba el juego. Se anota fuera de la
            # transacción, que ya se deshizo.
            monitor.evento(ahora, "rechazo", f"{id} quiso {accion}: {e}", jugador=id,
                           datos={"accion": accion, "args": args, "motivo": str(e), "plataforma": plat,
                                  "estado": foto(antes) if antes else None})
            raise
        cambios = describir(antes, j)
        monitor.evento(ahora, "accion", f"{id} {accion}: " + ("; ".join(cambios) or "sin cambios"),
                       jugador=id, datos={"accion": accion, "args": args, "cambios": cambios, "plataforma": plat,
                                          "antes": foto(antes), "despues": foto(j)})
        return vista(j, ahora, p)

    # --- Rivales ---------------------------------------------------------

    def ficha(yo: Jugador, otro: Jugador, ahora: datetime) -> dict:
        return {**identidad(otro), **a_json(ver_rival(yo, otro, ahora, params=p))}

    @app.get("/rivales")
    def lista_rivales(id: str = Depends(jugador_id),
                      ahora: datetime = Depends(ahora_abierto)) -> dict:
        """Los 5 sugeridos de esta hora y quienes te atacaron en las últimas 24 h."""
        todos = {j.id: j for j in repo.todos()}
        yo = todos[id]
        rng = random.Random(f"{id}|{hora_de_sugeridos(ahora).isoformat()}")
        elegidos = sugeridos(yo, list(todos.values()), ahora, rng, params=p)
        venganza = sorted({o for o in todos if o != id and es_venganza(yo, todos[o], ahora)})
        return {
            "sugeridos": [ficha(yo, todos[o], ahora) for o in elegidos],
            "venganza": [ficha(yo, todos[o], ahora) for o in venganza],
        }

    @app.get("/rivales/{rival}")
    def ver(rival: str, id: str = Depends(jugador_id),
            ahora: datetime = Depends(ahora_abierto)) -> dict:
        try:
            return ficha(repo.leer(id), repo.leer(rival), ahora)
        except KeyError:
            raise HTTPException(404, "no existe ese rival") from None

    # --- Pelea -----------------------------------------------------------

    @app.post("/pelea")
    def empezar(datos: Ataque, id: str = Depends(jugador_id),
                ahora: datetime = Depends(ahora_abierto)) -> dict:
        """Ataca a un rival o, con `negocio`, le da un golpe a ese negocio."""
        if datos.rival == id:
            raise AccionInvalida("no te podés atacar a vos mismo")
        with tomar(ahora, id, datos.rival) as (lote, en_curso):
            libre(en_curso, id)
            if datos.rival in en_curso:
                raise HTTPException(409, "el rival está en otra pelea")
            a, d, pelea = iniciar(lote[id], lote[datos.rival], ahora, enfoque=datos.enfoque,
                                  negocio=datos.negocio, params=p)
            if pelea.final is not None:  # golpe a un negocio sin guardia: sale bien solo
                res = pvp.terminar(lote, a, d, pelea, ahora, cfg.rng(), p)
                monitor.evento(ahora, "pelea", f"{id} golpeó el {datos.negocio} de {datos.rival} "
                               f"sin guardia (${res.botin:,})", jugador=id, rival=datos.rival,
                               datos=a_json(res))
                return {"pelea": None, "resultado": a_json(res)}
            lote.guardar(a)
            lote.guardar(d)
            lote.guardar_pelea(id, datos.rival, pelea, ahora)
            pg = PeleaGuardada(id, datos.rival, pelea, ahora)
        monitor.evento(ahora, "pelea", f"{id} empezó {'un golpe' if datos.negocio else 'un ataque'} "
                       f"contra {datos.rival}", jugador=id, rival=datos.rival)
        return {"pelea": pvp.vista_pelea(pg, id), "resultado": None}

    @app.post("/pelea/ronda")
    def ronda(datos: RondaIn, id: str = Depends(jugador_id),
              ahora: datetime = Depends(ahora_abierto)) -> dict:
        with tomar(ahora, id) as (lote, en_curso):
            pg = en_curso.get(id)
            if pg is None or pg.atacante != id:
                raise HTTPException(409, "no estás atacando a nadie")
            pelea = jugar_ronda(pg.pelea, datos.accion, cfg.rng(), objeto=datos.objeto, params=p)
            pg = PeleaGuardada(pg.atacante, pg.defensor, pelea, ahora)
            if pelea.final is None:
                lote.guardar_pelea(pg.atacante, pg.defensor, pelea, ahora)
                return {"pelea": pvp.vista_pelea(pg, id), "resultado": None}
            res = pvp.terminar(lote, lote[pg.atacante], lote[pg.defensor], pelea, ahora,
                               cfg.rng(), p)
        monitor.evento(ahora, "pelea", f"{pg.atacante} contra {pg.defensor}: {res.final} en "
                       f"{len(pelea.rondas)} rondas (${res.botin:,})", jugador=id, rival=pg.defensor,
                       datos={**a_json(res), "rondas": a_json(pelea.rondas)})
        return {"pelea": pvp.vista_pelea(pg, id), "resultado": a_json(res)}

    # --- Ranking y cierre ------------------------------------------------

    def momento_ranking() -> datetime:
        """El ranking se congela al cierre de la temporada."""
        ahora = cfg.reloj()
        return min(ahora, temporada.fin(cfg.inicio, params=p)) if cfg.inicio else ahora

    @app.get("/ranking/{tipo}")
    def ver_ranking(tipo: str, id: str = Depends(jugador_id)) -> dict:
        ahora = momento_ranking()
        todos = {j.id: j for j in repo.todos()}
        filas = ranking.tabla(list(todos.values()), tipo, ahora, params=p)
        primeros, propia = ranking.vista(filas, id, params=p)

        def fila(f: ranking.Fila) -> dict:
            return {**a_json(f), **identidad(todos[f.id])}

        return {
            "filas": [fila(f) for f in primeros],
            "propia": fila(propia) if propia else None,
            "podio": [fila(f) for f in ranking.podio(filas, params=p)],
        }

    @app.get("/cierre")
    def cierre(id: str = Depends(jugador_id)) -> dict:
        """La pantalla de cierre: podio de cada ranking y el resumen propio."""
        ahora = cfg.reloj()
        if cfg.inicio is None or temporada.estado(cfg.inicio, ahora, params=p) != "cerrada":
            raise HTTPException(409, "la temporada todavía no cerró")
        fin = momento_ranking()
        todos = repo.todos()
        podios = {
            t: [{**a_json(f), "nombre": next(j.nombre for j in todos if j.id == f.id)}
                for f in ranking.podio(ranking.tabla(todos, t, fin, params=p), params=p)]
            for t in ranking.TIPOS
        }
        return {"podios": podios, "resumen": temporada.resumen(repo.leer(id), fin, params=p)}

    # --- Testers -----------------------------------------------------------

    @app.get("/aviso")
    def aviso() -> dict:
        """El aviso de problemas conocidos, que se edita desde el panel. Vacío si no hay."""
        return repo.ajuste("aviso", {"texto": "", "version": ""})

    @app.post("/reporte")
    def reportar(datos: Reporte, request: Request, id: str = Depends(jugador_id)) -> dict:
        """El botón «Reportar»: guarda el comentario, la pantalla y el estado del jugador."""
        ahora = cfg.reloj()
        if repo.contar_eventos("reporte", id, ahora - timedelta(days=1)) >= p["servidor"]["reportes_por_dia"]:
            raise HTTPException(429, "ya mandaste muchos reportes hoy; seguí mañana o escribinos por Discord")
        monitor.evento(ahora, "reporte", datos.texto, jugador=id, datos={
            "pantalla": datos.pantalla, "contexto": datos.contexto,
            "plataforma": request.state.plataforma, "estado": jugador_a_json(repo.leer(id))})
        return {"ok": True}

    @app.post("/encuesta")
    def encuesta(datos: Encuesta, request: Request, id: str = Depends(jugador_id)) -> dict:
        """La encuesta del cierre: una por jugador."""
        if repo.contar_eventos("encuesta", id):
            raise HTTPException(409, "ya respondiste la encuesta: gracias")
        monitor.evento(cfg.reloj(), "encuesta", f"puntaje {datos.puntaje}", jugador=id,
                       datos={**datos.model_dump(), "plataforma": request.state.plataforma})
        return {"ok": True}

    @app.get("/catalogo")
    def catalogo() -> dict:
        """Los números públicos del juego, para que la app muestre precios, tiempos y botines.

        Son los mismos de datos/parametros.toml; se dejan afuera los de la IA y las listas de nombres.
        """
        return {k: v for k, v in p.items() if k not in ("ia", "nombres")}

    # La aplicación web y el arte: van al final, así las rutas de la API tienen prioridad.
    app.mount("/arte", Archivos(directory=ARTE, cache="public, max-age=86400"), name="arte")
    app.mount("/fuentes", Archivos(directory=WEB / "fuentes", cache="public, max-age=604800"), name="fuentes")
    app.mount("/", Archivos(directory=WEB, html=True, cache="no-cache"), name="web")
    return app
