"""Administrar y correr el servidor.

    python -m blot.servidor invitar 15        # crea 15 códigos de invitación
    python -m blot.servidor poblar 20         # crea los rivales de la IA
    python -m blot.servidor correr            # levanta la API en el puerto 8000; la IA juega sola
    python -m blot.servidor restaurar ARCHIVO # carga un respaldo en una base vacía

Lo normal es no usar `correr` a mano: el panel de control (python -m
blot.control) lo enciende y lo apaga con la configuración guardada.

La base sale de BLOT_DB (por defecto, blot.db en SQLite, para desarrollo; en la
prueba, algo como postgresql+psycopg://blot:clave@localhost/blot). El inicio
de la temporada sale de BLOT_INICIO en ISO 8601, por ejemplo
2027-01-04T10:00-03:00; sin él, no hay calendario de temporada. Además:
BLOT_HORARIO=0 ignora el horario, BLOT_IA=0 arranca con la IA en pausa,
BLOT_ADMIN_TOKEN habilita /admin y BLOT_RESPALDOS es la carpeta del respaldo diario.
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import random
from datetime import datetime
from pathlib import Path

from blot.servidor.app import Config, crear_app
from blot.servidor.ia import poblar
from blot.servidor.repositorio import Repositorio


def _config() -> Config:
    inicio = os.environ.get("BLOT_INICIO")
    return Config(
        url=os.environ.get("BLOT_DB", "sqlite:///blot.db"),
        inicio=datetime.fromisoformat(inicio) if inicio else None,
        respetar_horario=os.environ.get("BLOT_HORARIO", "1") != "0",
        ia_activa=os.environ.get("BLOT_IA", "1") != "0",
        admin_token=os.environ.get("BLOT_ADMIN_TOKEN") or None,
        respaldos=Path(r) if (r := os.environ.get("BLOT_RESPALDOS")) else None,
    )


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m blot.servidor")
    sub = ap.add_subparsers(dest="comando", required=True)
    inv = sub.add_parser("invitar", help="crear códigos de invitación")
    inv.add_argument("cantidad", type=int)
    pob = sub.add_parser("poblar", help="crear los rivales de la IA")
    pob.add_argument("cantidad", type=int)
    res = sub.add_parser("restaurar", help="cargar un respaldo en una base vacía")
    res.add_argument("archivo", type=Path)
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
    elif args.comando == "restaurar":
        repo = Repositorio(cfg.url)
        repo.crear_tablas()
        with gzip.open(args.archivo, "rt", encoding="utf-8") as f:
            repo.importar(json.load(f))
        print(f"restaurado: {len(repo.ids())} jugadores")
    else:
        import uvicorn

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        app = crear_app(cfg)
        servidor = uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.puerto))
        app.state.uvicorn = servidor  # para apagarlo ordenadamente desde el panel
        servidor.run()


if __name__ == "__main__":
    main()
