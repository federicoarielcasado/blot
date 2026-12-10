"""Dónde vive el estado: una fila por jugador, con su estado en JSON.

Por qué JSON y no una tabla por cosa: las reglas ya trabajan con el jugador
entero (un `Jugador` congelado que se avanza en el tiempo), y en el MVP no
hay consultas que crucen datos de muchos jugadores salvo el ranking, que
recorre unos 35. Guardarlo entero es simple y no se desincroniza de las
reglas. Lo que sí tiene que ser único en el servidor (el token, el nombre y
el emblema de la organización) va en columnas propias con índice único, así
la base lo garantiza aunque dos jugadores elijan lo mismo a la vez.

Con SQLAlchemy Core el mismo código corre sobre SQLite (tests y desarrollo)
y sobre PostgreSQL (la prueba). `bloquear` toma las filas con
SELECT ... FOR UPDATE en orden de id: dos peleas cruzadas no se trancan.
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError
from sqlalchemy import event
from sqlalchemy.pool import StaticPool

from blot.reglas.combate import Pelea
from blot.reglas.estado import AccionInvalida, Jugador
from blot.reglas.organizacion import clave
from blot.servidor.serializacion import a_json, de_json, jugador_a_json, jugador_de_json

metadata = MetaData()

jugadores = Table(
    "jugadores",
    metadata,
    Column("id", String(32), primary_key=True),
    Column("estado", JSON().with_variant(JSONB(), "postgresql"), nullable=False),
    Column("version", Integer, nullable=False, default=1),
    Column("es_ia", Boolean, nullable=False, default=False),
    Column("token_hash", String(64), unique=True),
    Column("nombre_clave", String(64), unique=True),   # nombre de la organización, comparable
    Column("emblema_clave", String(64), unique=True),
)

# Una pelea por rondas a medio jugar. Cada jugador está en una sola a la vez,
# como atacante o como defensor; mientras dura, ninguno de los dos puede actuar.
peleas = Table(
    "peleas",
    metadata,
    Column("atacante", String(32), ForeignKey("jugadores.id"), primary_key=True),
    Column("defensor", String(32), ForeignKey("jugadores.id"), nullable=False, unique=True),
    Column("estado", JSON().with_variant(JSONB(), "postgresql"), nullable=False),
    Column("ultima", DateTime(timezone=True), nullable=False),  # última ronda o inicio
)

# Cuándo entra cada rival de la IA la próxima vez.
agenda_ia = Table(
    "agenda_ia",
    metadata,
    Column("id", String(32), ForeignKey("jugadores.id"), primary_key=True),
    Column("proxima", DateTime(timezone=True), nullable=False),
)

# Cada dispositivo desde el que entra un jugador tiene su propio token: el mismo
# código de invitación sirve para entrar desde la PC y desde el celular.
sesiones = Table(
    "sesiones",
    metadata,
    Column("token_hash", String(64), primary_key=True),
    Column("jugador", String(32), nullable=False, index=True),
    Column("creada", DateTime(timezone=True), nullable=False),
)

# Lo que pasó: acciones, sesiones de la IA, peleas. Queda para el historial de
# cada jugador y para analizar la temporada (calibrar la IA y el juego).
eventos = Table(
    "eventos",
    metadata,
    Column("n", Integer, primary_key=True, autoincrement=True),
    Column("cuando", DateTime(timezone=True), nullable=False, index=True),
    Column("tipo", String(16), nullable=False),
    Column("jugador", String(32), index=True),
    Column("rival", String(32), index=True),
    Column("texto", Text, nullable=False),
    Column("datos", JSON().with_variant(JSONB(), "postgresql")),
)

# Ajustes que se cambian desde el panel sin reiniciar: el aviso de problemas conocidos.
ajustes = Table(
    "ajustes",
    metadata,
    Column("clave", String(32), primary_key=True),
    Column("valor", JSON().with_variant(JSONB(), "postgresql")),
)

invitaciones = Table(
    "invitaciones",
    metadata,
    Column("codigo", String(32), primary_key=True),
    Column("jugador", String(32), ForeignKey("jugadores.id")),
    Column("usada", DateTime(timezone=True)),
)


def _utc(t: datetime) -> datetime:
    """SQLite devuelve las fechas sin zona: se guardaron en UTC."""
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def hash_token(token: str) -> str:
    """Se guarda el hash: si se filtra la base, los tokens no sirven."""
    return hashlib.sha256(token.encode()).hexdigest()


def _clave_emblema(j: Jugador) -> str | None:
    e = j.emblema
    if e is None:
        return None
    return "|".join((e.marco, e.color, e.estilo, e.simbolo or "", e.iniciales or ""))


def _columnas(j: Jugador) -> dict:
    return {
        "estado": jugador_a_json(j),
        "nombre_clave": clave(j.nombre) or None,
        "emblema_clave": _clave_emblema(j),
    }


@dataclass(frozen=True)
class PeleaGuardada:
    atacante: str
    defensor: str
    pelea: Pelea
    ultima: datetime


@dataclass
class Lote:
    """Los jugadores bloqueados en una transacción. Lo que se `guarda` se escribe al salir."""

    jugadores: dict[str, Jugador]
    con: Connection | None = None
    cambios: dict[str, Jugador] = field(default_factory=dict)

    def pelea(self, id: str) -> PeleaGuardada | None:
        """La pelea en curso del jugador, como atacante o como defensor."""
        fila = self.con.execute(
            select(peleas).where((peleas.c.atacante == id) | (peleas.c.defensor == id))
        ).first()
        if fila is None:
            return None
        return PeleaGuardada(fila.atacante, fila.defensor, de_json(Pelea, fila.estado),
                             _utc(fila.ultima))

    def guardar_pelea(self, atacante: str, defensor: str, pelea: Pelea, ahora: datetime) -> None:
        # En UTC: SQLite guarda la hora sin zona y al leerla se toma como UTC.
        fila = {"estado": a_json(pelea), "ultima": ahora.astimezone(timezone.utc)}
        if self.con.execute(select(peleas.c.atacante).where(peleas.c.atacante == atacante)).first():
            self.con.execute(update(peleas).where(peleas.c.atacante == atacante).values(**fila))
        else:
            self.con.execute(insert(peleas).values(atacante=atacante, defensor=defensor, **fila))

    def borrar_pelea(self, atacante: str) -> None:
        self.con.execute(delete(peleas).where(peleas.c.atacante == atacante))

    def __getitem__(self, id: str) -> Jugador:
        return self.cambios.get(id, self.jugadores[id])

    def guardar(self, j: Jugador) -> None:
        if j.id not in self.jugadores:
            raise KeyError(f"{j.id} no está bloqueado en esta transacción")
        self.cambios[j.id] = j


class Repositorio:
    def __init__(self, url: str = "sqlite://"):
        opciones = {}
        if url in ("sqlite://", "sqlite:///:memory:"):
            # Una base en memoria por conexión: con StaticPool todos usan la misma.
            opciones = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
        elif url.startswith("sqlite"):
            opciones = {"connect_args": {"timeout": 30}}  # espera hasta 30 s si otro está escribiendo
        self.engine = create_engine(url, **opciones)
        self.sqlite = self.engine.dialect.name == "sqlite"
        if self.sqlite and url not in ("sqlite://", "sqlite:///:memory:"):
            @event.listens_for(self.engine, "connect")
            def _wal(conexion, _):
                # WAL: los que leen no esperan al que escribe, y el que escribe no espera a los que leen.
                conexion.execute("PRAGMA journal_mode=WAL")

    def _escribir(self, con: Connection) -> None:
        """En SQLite, toma ya el permiso de escritura de la base.

        SQLite no tiene SELECT ... FOR UPDATE: dos transacciones que leen al mismo
        jugador y después lo guardan se pisarían. Con una escritura vacía al
        principio, la segunda espera a que la primera termine y lee lo nuevo. Es
        un candado de toda la base, pero cada transacción dura milisegundos.
        """
        if self.sqlite:
            con.execute(update(ajustes).where(ajustes.c.clave == "").values(valor=None))

    def crear_tablas(self) -> None:
        metadata.create_all(self.engine)

    # --- Invitaciones y sesiones ------------------------------------------

    def crear_invitaciones(self, cantidad: int) -> list[str]:
        codigos = [secrets.token_hex(4).upper() for _ in range(cantidad)]
        with self.engine.begin() as con:
            con.execute(insert(invitaciones), [{"codigo": c} for c in codigos])
        return codigos

    def canjear(self, codigo: str, j: Jugador, ahora: datetime) -> str:
        """Usa la invitación, crea al jugador y devuelve su token (se muestra una sola vez)."""
        token = secrets.token_urlsafe(32)
        with self.engine.begin() as con:
            self._escribir(con)
            fila = con.execute(
                select(invitaciones).where(invitaciones.c.codigo == codigo.strip().upper())
                .with_for_update()
            ).first()
            if fila is None:
                raise AccionInvalida("ese código de invitación no existe")
            if fila.jugador is not None:
                raise AccionInvalida("ese código de invitación ya se usó")
            con.execute(insert(jugadores).values(
                id=j.id, es_ia=j.es_ia, token_hash=hash_token(token), version=1, **_columnas(j)))
            con.execute(update(invitaciones).where(invitaciones.c.codigo == fila.codigo)
                        .values(jugador=j.id, usada=ahora.astimezone(timezone.utc)))
        return token

    def volver(self, codigo: str, ahora: datetime) -> tuple[str, str] | None:
        """Entrar desde otro dispositivo con el código ya usado: un token nuevo para el mismo jugador.

        Devuelve (token, jugador), o None si el código no se usó todavía.
        """
        with self.engine.begin() as con:
            self._escribir(con)
            jugador = con.execute(select(invitaciones.c.jugador)
                                  .where(invitaciones.c.codigo == codigo.strip().upper())).scalar()
            if jugador is None:
                return None
            token = secrets.token_urlsafe(32)
            con.execute(insert(sesiones).values(token_hash=hash_token(token), jugador=jugador,
                                                creada=ahora.astimezone(timezone.utc)))
        return token, jugador

    def id_por_token(self, token: str) -> str | None:
        h = hash_token(token)
        with self.engine.connect() as con:
            return (con.execute(select(jugadores.c.id).where(jugadores.c.token_hash == h)).scalar()
                    or con.execute(select(sesiones.c.jugador).where(sesiones.c.token_hash == h)).scalar())

    # --- Jugadores ---------------------------------------------------------

    def agregar(self, j: Jugador) -> None:
        """Un jugador sin invitación ni token: los rivales de la IA."""
        with self.engine.begin() as con:
            con.execute(insert(jugadores).values(id=j.id, es_ia=j.es_ia, version=1, **_columnas(j)))

    def leer(self, id: str) -> Jugador:
        with self.engine.connect() as con:
            estado = con.execute(select(jugadores.c.estado).where(jugadores.c.id == id)).scalar()
        if estado is None:
            raise KeyError(id)
        return jugador_de_json(estado)

    def todos(self) -> list[Jugador]:
        with self.engine.connect() as con:
            filas = con.execute(select(jugadores.c.estado).order_by(jugadores.c.id)).scalars()
            return [jugador_de_json(e) for e in filas]

    @contextmanager
    def bloquear(self, *ids: str) -> Iterator[Lote]:
        """Toma a los jugadores para cambiarlos; nadie más los toca hasta que termina."""
        with self.engine.begin() as con:
            self._escribir(con)
            lote = Lote(self._tomar(con, sorted(set(ids))), con)
            yield lote
            try:
                for j in lote.cambios.values():
                    con.execute(update(jugadores).where(jugadores.c.id == j.id)
                                .values(version=jugadores.c.version + 1, **_columnas(j)))
            except IntegrityError as e:
                raise AccionInvalida("ese nombre o emblema ya lo tiene otra organización") from e

    def ids(self) -> list[str]:
        with self.engine.connect() as con:
            return list(con.execute(select(jugadores.c.id).order_by(jugadores.c.id)).scalars())

    def agendar(self, id: str, proxima: datetime) -> None:
        proxima = proxima.astimezone(timezone.utc)
        with self.engine.begin() as con:
            self._escribir(con)
            if con.execute(select(agenda_ia.c.id).where(agenda_ia.c.id == id)).first():
                con.execute(update(agenda_ia).where(agenda_ia.c.id == id).values(proxima=proxima))
            else:
                con.execute(insert(agenda_ia).values(id=id, proxima=proxima))

    def agenda_vencida(self, ahora: datetime) -> list[str]:
        """Los rivales de la IA a los que ya les toca entrar."""
        with self.engine.connect() as con:
            filas = con.execute(select(agenda_ia).order_by(agenda_ia.c.proxima)).all()
        return [f.id for f in filas if _utc(f.proxima) <= ahora]

    def proxima_de(self, id: str) -> datetime | None:
        with self.engine.connect() as con:
            t = con.execute(select(agenda_ia.c.proxima).where(agenda_ia.c.id == id)).scalar()
        return _utc(t) if t is not None else None

    # --- Para el panel de control ------------------------------------------

    def peleas_en_curso(self) -> list[PeleaGuardada]:
        with self.engine.connect() as con:
            filas = con.execute(select(peleas).order_by(peleas.c.ultima)).all()
        return [PeleaGuardada(f.atacante, f.defensor, de_json(Pelea, f.estado), _utc(f.ultima))
                for f in filas]

    def invitaciones(self) -> list[dict]:
        with self.engine.connect() as con:
            filas = con.execute(select(invitaciones).order_by(invitaciones.c.usada.desc(),
                                                              invitaciones.c.codigo)).all()
        return [{"codigo": f.codigo, "jugador": f.jugador,
                 "usada": _utc(f.usada).isoformat() if f.usada else None} for f in filas]

    def agenda(self) -> list[tuple[str, datetime]]:
        with self.engine.connect() as con:
            filas = con.execute(select(agenda_ia).order_by(agenda_ia.c.proxima)).all()
        return [(f.id, _utc(f.proxima)) for f in filas]

    def agregar_evento(self, cuando: datetime, tipo: str, texto: str, jugador: str | None = None,
                       rival: str | None = None, datos: dict | None = None) -> None:
        with self.engine.begin() as con:
            con.execute(insert(eventos).values(cuando=cuando.astimezone(timezone.utc), tipo=tipo,
                                               texto=texto, jugador=jugador, rival=rival, datos=datos))

    def eventos(self, jugador: str | None = None, limite: int | None = 200,
                tipos: tuple[str, ...] = ()) -> list[dict]:
        """Los eventos, del más nuevo al más viejo; con `jugador`, los suyos y los que lo tocan."""
        q = select(eventos).order_by(eventos.c.n.desc())
        if jugador is not None:
            q = q.where((eventos.c.jugador == jugador) | (eventos.c.rival == jugador))
        if tipos:
            q = q.where(eventos.c.tipo.in_(tipos))
        if limite is not None:
            q = q.limit(limite)
        with self.engine.connect() as con:
            filas = con.execute(q).mappings().all()
        return [{**f, "cuando": _utc(f["cuando"]).isoformat()} for f in filas]

    def contar_eventos(self, tipo: str, jugador: str, desde: datetime | None = None) -> int:
        q = select(func.count()).select_from(eventos).where(eventos.c.tipo == tipo, eventos.c.jugador == jugador)
        if desde is not None:
            q = q.where(eventos.c.cuando >= desde.astimezone(timezone.utc))
        with self.engine.connect() as con:
            return con.execute(q).scalar_one()

    # --- Ajustes ------------------------------------------------------------

    def ajuste(self, clave: str, defecto=None):
        with self.engine.connect() as con:
            fila = con.execute(select(ajustes.c.valor).where(ajustes.c.clave == clave)).first()
        return defecto if fila is None else fila.valor

    def fijar_ajuste(self, clave: str, valor) -> None:
        with self.engine.begin() as con:
            self._escribir(con)
            if con.execute(update(ajustes).where(ajustes.c.clave == clave).values(valor=valor)).rowcount == 0:
                con.execute(insert(ajustes).values(clave=clave, valor=valor))

    # --- Respaldos ------------------------------------------------------------

    def exportar(self) -> dict:
        """Todas las tablas en JSON: sirve igual para SQLite y para PostgreSQL."""
        datos = {"version": 1}
        with self.engine.connect() as con:
            for tabla in metadata.sorted_tables:
                filas = []
                for f in con.execute(select(tabla)).mappings():
                    filas.append({k: (_utc(v).isoformat() if isinstance(v, datetime) else v)
                                  for k, v in f.items()})
                datos[tabla.name] = filas
        return datos

    def importar(self, datos: dict) -> None:
        """Carga un respaldo en una base vacía."""
        if self.ids():
            raise AccionInvalida("la base no está vacía: el respaldo se carga en una base nueva")
        with self.engine.begin() as con:
            for tabla in metadata.sorted_tables:  # en orden: primero los jugadores
                filas = []
                for f in datos.get(tabla.name, []):
                    filas.append({k: (datetime.fromisoformat(v)
                                      if isinstance(tabla.c[k].type, DateTime) and v else v)
                                  for k, v in f.items()})
                if filas:
                    con.execute(insert(tabla), filas)

    def rival_en_pelea(self, id: str) -> str | None:
        """Con quién está peleando el jugador, sin bloquear: para saber a quién bloquear."""
        with self.engine.connect() as con:
            fila = con.execute(
                select(peleas.c.atacante, peleas.c.defensor)
                .where((peleas.c.atacante == id) | (peleas.c.defensor == id))
            ).first()
        if fila is None:
            return None
        return fila.defensor if fila.atacante == id else fila.atacante

    def _tomar(self, con: Connection, ids: list[str]) -> dict[str, Jugador]:
        filas = con.execute(
            select(jugadores.c.id, jugadores.c.estado).where(jugadores.c.id.in_(ids))
            .order_by(jugadores.c.id).with_for_update()
        ).all()
        encontrados = {f.id: jugador_de_json(f.estado) for f in filas}
        faltan = set(ids) - set(encontrados)
        if faltan:
            raise KeyError(", ".join(sorted(faltan)))
        return encontrados
