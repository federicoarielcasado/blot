"""Administrar y correr el servidor.

    python -m blot.servidor invitar 15        # crea 15 códigos de invitación
    python -m blot.servidor poblar 20         # crea los rivales de la IA
    python -m blot.servidor correr            # levanta la API en el puerto 8000; la IA juega sola

La base sale de BLOT_DB (por defecto, blot.db en SQLite, para desarrollo; en la
prueba, algo como postgresql+psycopg://blot:clave@localhost/blot). El inicio
de la temporada sale de BLOT_INICIO en ISO 8601, por ejemplo
2027-01-04T10:00-03:00; sin él, no hay calendario de temporada.
"""

from __future__ import annotations

import argparse
import os
import random
from datetime import datetime

from blot.servidor.app import Config, crear_app
from blot.servidor.ia import poblar
from blot.servidor.repositorio import Repositorio


def _config() -> Config:
    inicio = os.environ.get("BLOT_INICIO")
    return Config(
        url=os.environ.get("BLOT_DB", "sqlite:///blot.db"),
        inicio=datetime.fromisoformat(inicio) if inicio else None,
        respetar_horario=os.environ.get("BLOT_HORARIO", "1") != "0",
    )


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m blot.servidor")
    sub = ap.add_subparsers(dest="comando", required=True)
    inv = sub.add_parser("invitar", help="crear códigos de invitación")
    inv.add_argument("cantidad", type=int)
    pob = sub.add_parser("poblar", help="crear los rivales de la IA")
    pob.add_argument("cantidad", type=int)
    corr = sub.add_parser("correr", help="levantar la API")
    corr.add_argument("--puerto", type=int, default=8000)
    corr.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()

    cfg = _config()
    if args.comando == "invitar":
        repo = Repositorio(cfg.url)
        repo.crear_tablas()
        for codigo in repo.crear_invitaciones(args.cantidad):
            print(codigo)
    elif args.comando == "poblar":
        repo = Repositorio(cfg.url)
        repo.crear_tablas()
        ids = poblar(repo, args.cantidad, cfg.reloj(), random.SystemRandom(), cfg.params)
        for j in (repo.leer(i) for i in ids):
            print(f"{j.id}  {j.nombre}")
    else:
        import uvicorn

        uvicorn.run(crear_app(cfg), host=args.host, port=args.puerto)


if __name__ == "__main__":
    main()
