"""Prueba de carga: muchos jugadores a la vez contra un servidor de verdad.

Levanta el servidor en una base temporal (con la IA jugando), entra con N
jugadores y los hace jugar sin pausa durante unos minutos: mirar el estado,
cobrar, encolar, mirar rivales y el ranking, pelear. Es mucho más intenso que
la prueba real, donde cada uno entra un rato unas pocas veces por día.

Al final muestra, por ruta, cuántos pedidos hubo, los tiempos y los errores,
y revisa que la plata de cada jugador no haya quedado negativa.

uso: python herramientas/carga.py [--jugadores 35] [--minutos 2] [--ia 20]
"""

from __future__ import annotations

import argparse
import os
import random
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict
from itertools import product
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
CLAVE = "carga-local"


def levantar(puerto: int, base: Path, ia: int) -> subprocess.Popen:
    entorno = {**os.environ, "BLOT_DB": f"sqlite:///{base.as_posix()}", "BLOT_HORARIO": "0",
               "BLOT_ADMIN_TOKEN": CLAVE, "PYTHONIOENCODING": "utf-8"}
    py = sys.executable
    subprocess.run([py, "-m", "blot.servidor", "poblar", str(ia)], env=entorno, cwd=RAIZ,
                   check=True, capture_output=True)
    proc = subprocess.Popen([py, "-m", "blot.servidor", "correr", "--puerto", str(puerto)], env=entorno,
                            cwd=RAIZ, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            if httpx.get(f"http://127.0.0.1:{puerto}/salud").status_code == 200:
                return proc
        except httpx.HTTPError:
            time.sleep(0.2)
    proc.kill()
    raise SystemExit("el servidor no arrancó")


class Medidor:
    def __init__(self):
        self.tiempos: dict[str, list[float]] = defaultdict(list)
        self.estados: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
        self.candado = threading.Lock()

    def medir(self, cliente: httpx.Client, metodo: str, ruta: str, nombre: str, **kw) -> httpx.Response | None:
        t = time.perf_counter()
        try:
            r = cliente.request(metodo, ruta, **kw)
            codigo = r.status_code
        except httpx.HTTPError:
            r, codigo = None, 0
        ms = (time.perf_counter() - t) * 1000
        with self.candado:
            self.tiempos[nombre].append(ms)
            self.estados[nombre][codigo] += 1
        return r


def jugador(url: str, codigo: str, n: int, hasta: float, m: Medidor, emblema: dict, semilla: int) -> None:
    rng = random.Random(semilla)
    with httpx.Client(base_url=url, timeout=60) as c:
        r = c.post("/ingresar", json={"codigo": codigo})
        c.headers["Authorization"] = f"Bearer {r.json()['token']}"
        c.post("/organizacion", json={"nombre": f"Los de la Carga {n:02d}", "emblema": emblema})
        c.post("/acciones/bienvenida_saltar", json={})
        while time.time() < hasta:
            m.medir(c, "GET", "/estado", "GET /estado")
            elegido = rng.random()
            if elegido < 0.25:
                m.medir(c, "POST", "/acciones/encolar", "encolar", json={"trabajo": "robar_muelle"})
            elif elegido < 0.40:
                m.medir(c, "POST", "/acciones/cobrar", "cobrar", json={})
            elif elegido < 0.55:
                m.medir(c, "GET", "/rivales", "GET /rivales")
            elif elegido < 0.65:
                m.medir(c, "GET", "/ranking/patrimonio", "GET /ranking")
            elif elegido < 0.75:
                m.medir(c, "POST", "/acciones/comprar", "comprar", json={"articulo": "navaja"})
            elif elegido < 0.85:
                r = m.medir(c, "GET", "/rivales", "GET /rivales")
                rivales = r.json()["sugeridos"] if r is not None and r.status_code == 200 else []
                libres = [x for x in rivales if not x["motivo"]]
                if libres:
                    r = m.medir(c, "POST", "/pelea", "POST /pelea", json={"rival": rng.choice(libres)["id"]})
                    for _ in range(30):
                        if r is None or r.status_code != 200 or r.json()["resultado"]:
                            break
                        r = m.medir(c, "POST", "/pelea/ronda", "POST /pelea/ronda", json={"accion": "atacar"})
            else:
                m.medir(c, "POST", "/acciones/abrir", "abrir", json={"tipo": "punto_de_venta"})
            time.sleep(rng.uniform(0.2, 1.0))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jugadores", type=int, default=35)
    ap.add_argument("--minutos", type=float, default=2)
    ap.add_argument("--ia", type=int, default=20)
    ap.add_argument("--puerto", type=int, default=8099)
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as carpeta:
        base = Path(carpeta) / "carga.db"
        proc = levantar(args.puerto, base, args.ia)
        url = f"http://127.0.0.1:{args.puerto}"
        try:
            admin = {"X-Admin": CLAVE}
            codigos = []
            for falta in range(args.jugadores, 0, -100):
                codigos += httpx.post(f"{url}/admin/invitaciones", json={"cantidad": min(falta, 100)},
                                      headers=admin).json()
            emblemas = [{"marco": a, "color": b, "estilo": c, "simbolo": d} for a, b, c, d in product(
                ["circulo", "escudo", "rombo"], ["hueso", "ocre", "lila", "acero"], ["lleno", "contorno"],
                ["dado", "rayo", "ojo", "llave"])]
            m = Medidor()
            hasta = time.time() + args.minutos * 60
            hilos = [threading.Thread(target=jugador, args=(url, cod, i, hasta, m, emblemas[i], i))
                     for i, cod in enumerate(codigos)]
            print(f"{args.jugadores} jugadores y {args.ia} rivales de la IA durante {args.minutos:g} minutos…")
            for h in hilos:
                h.start()
            for h in hilos:
                h.join()

            print(f"\n{'Ruta':<20}{'Pedidos':>9}{'p50 ms':>9}{'p95 ms':>9}{'máx ms':>9}  Respuestas")
            total = 0
            for nombre, ts in sorted(m.tiempos.items()):
                ts.sort()
                total += len(ts)
                p95 = ts[min(len(ts) - 1, int(len(ts) * 0.95))]
                codigos_r = ", ".join(f"{k}: {v}" for k, v in sorted(m.estados[nombre].items()))
                print(f"{nombre:<20}{len(ts):>9}{statistics.median(ts):>9.0f}{p95:>9.0f}{ts[-1]:>9.0f}  {codigos_r}")
            errores = sum(v for e in m.estados.values() for k, v in e.items() if k == 0 or k >= 500)
            print(f"\n{total} pedidos, {total / (args.minutos * 60):.1f} por segundo; errores del servidor: {errores}")

            jugadores = httpx.get(f"{url}/admin/jugadores", headers=admin).json()
            negativos = [j["nombre"] for j in jugadores if j["sucio"] < 0 or j["limpio"] < 0]
            ia = httpx.get(f"{url}/admin/resumen", headers=admin).json()
            print(f"Plata negativa: {', '.join(negativos) or 'nadie'}")
            print(f"Peleas: {sum(j['peleas'].get('gano', 0) + j['peleas'].get('perdio', 0) for j in jugadores) // 2}"
                  f" · jugadores en la base: {len(jugadores)} · IA activa: {ia.get('ia_activa')}")
            for e in httpx.get(f"{url}/admin/errores", headers=admin).json()[-5:]:
                print("\nError del servidor en", e["donde"])
                print(e["detalle"][-1500:])
        finally:
            httpx.post(f"{url}/admin/apagar", headers={"X-Admin": CLAVE})
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
