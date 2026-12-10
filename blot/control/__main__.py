"""python -m blot.control: abre el panel de control en el navegador.

    python -m blot.control              # http://127.0.0.1:8100
    python -m blot.control --puerto 8200 --sin-navegador
"""

from __future__ import annotations

import argparse
import threading
import webbrowser

import uvicorn

from blot.control.app import crear_app


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m blot.control")
    ap.add_argument("--puerto", type=int, default=8100)
    ap.add_argument("--sin-navegador", action="store_true")
    args = ap.parse_args()
    url = f"http://127.0.0.1:{args.puerto}"
    if not args.sin_navegador:
        threading.Timer(1.0, webbrowser.open, (url,)).start()
    print(f"Panel de control en {url} (Ctrl+C para cerrarlo; el servidor sigue andando)")
    uvicorn.run(crear_app(), host="127.0.0.1", port=args.puerto, log_level="warning")


if __name__ == "__main__":
    main()
