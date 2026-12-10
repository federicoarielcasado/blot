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
from datetime import datetime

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
    create_engine,
    insert,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

from blot.reglas.estado import AccionInvalida, Jugador
from blot.reglas.organizacion import clave
from blot.servidor.serializacion import jugador_a_json, jugador_de_json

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

invitaciones = Table(
    "invitaciones",
    metadata,
    Column("codigo", String(32), primary_key=True),
    Column("jugador", String(32), ForeignKey("jugadores.id")),
    Column("usada", DateTime(timezone=True)),
)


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


@dataclass
class Lote:
    """Los jugadores bloqueados en una transacción. Lo que se `guarda` se escribe al salir."""

    jugadores: dict[str, Jugador]
    cambios: dict[str, Jugador] = field(default_factory=dict)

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
        self.engine = create_engine(url, **opciones)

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
                        .values(jugador=j.id, usada=ahora))
        return token

    def id_por_token(self, token: str) -> str | None:
        with self.engine.connect() as con:
            return con.execute(
                select(jugadores.c.id).where(jugadores.c.token_hash == hash_token(token))
            ).scalar()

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
            lote = Lote(self._tomar(con, sorted(set(ids))))
            yield lote
            try:
                for j in lote.cambios.values():
                    con.execute(update(jugadores).where(jugadores.c.id == j.id)
                                .values(version=jugadores.c.version + 1, **_columnas(j)))
            except IntegrityError as e:
                raise AccionInvalida("ese nombre o emblema ya lo tiene otra organización") from e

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
