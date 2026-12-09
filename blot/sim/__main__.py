"""Corre la simulación de temporada e imprime el informe de la fase 0.

    python -m blot.sim                      # todos los perfiles, 14 días
    python -m blot.sim --semillas 20        # promedia 20 temporadas por perfil
    python -m blot.sim --cola 1,2,3,5,8     # experimento de lugares en la cola
    python -m blot.sim --csv                # además guarda la serie diaria en salidas/
    python -m blot.sim --pvp --semillas 3   # mundo compartido con PvP
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
import tomllib
from datetime import timedelta
from pathlib import Path

from blot.reglas.parametros import cargar
from blot.sim.calibracion import tasas_guardia
from blot.sim.informe_mundo import informe_pvp
from blot.sim.simulacion import (
    INICIO,
    Resultado,
    cierre_del_dia,
    con_cambios,
    con_cola,
    perfiles,
    simular,
)

SALIDAS = Path(__file__).resolve().parents[2] / "salidas"


def correr(nombre: str, semillas: int, p: dict) -> list[Resultado]:
    perfil = perfiles(p)[nombre]
    return [simular(perfil, semilla=s, params=p) for s in range(semillas)]


def media(valores) -> float:
    valores = [v for v in valores if v is not None]
    return statistics.mean(valores) if valores else float("nan")


def resumen(nombre: str, corridas: list[Resultado], p: dict) -> dict:
    dias = p["temporada"]["dias"]
    inicio = INICIO + timedelta(hours=p["temporada"]["horario_servidor"][0])
    fin = cierre_del_dia(dias, p)
    sin_nivel = lambda n: sum(r.dia_nivel(n) is None for r in corridas)  # noqa: E731
    return {
        "perfil": nombre,
        "patrimonio": media(r.patrimonio for r in corridas),
        "equipo": media(r.dias[-1]["equipo"] for r in corridas),
        "nivel": media(r.dias[-1]["nivel"] for r in corridas),
        "respeto": media(r.dias[-1]["respeto"] for r in corridas),
        "trabajos": media(r.dias[-1]["trabajos_ok"] for r in corridas),
        "dia_n4": media(r.dia_nivel(4) for r in corridas),
        "dia_n8": media(r.dia_nivel(8) for r in corridas),
        "sin_n8": sin_nivel(8),
        "hueco": max(r.hueco_maximo(inicio, fin) for r in corridas),
        "agotado": media(r.dia_agotado(inicio) for r in corridas),
        "serie": [media(r.dias[d]["patrimonio"] for r in corridas) for d in range(dias)],
    }


def imprimir_tabla(filas: list[dict]) -> None:
    print(f"{'perfil':<11}{'patrimonio':>12}{'en equipo':>11}{'nivel':>7}{'respeto':>9}{'trabajos':>10}"
          f"{'día n4':>8}{'día n8':>8}{'hueco máx':>11}{'compró todo':>13}")
    for f in filas:
        n8 = f"{f['dia_n8']:.1f}" if f["sin_n8"] == 0 else f"{f['dia_n8']:.1f}*"
        print(f"{f['perfil']:<11}{f['patrimonio']:>12,.0f}{f['equipo']:>11,.0f}{f['nivel']:>7.1f}{f['respeto']:>9,.0f}"
              f"{f['trabajos']:>10.0f}{f['dia_n4']:>8.1f}{n8:>8}{f['hueco']:>9.1f} d"
              f"{f['agotado']:>11.1f} d")


def cruce(a: list[float], b: list[float]) -> int | None:
    """Primer día en que la serie `b` alcanza o pasa a la `a`, después de haber estado abajo."""
    abajo = False
    for dia, (x, y) in enumerate(zip(a, b), start=1):
        if y < x:
            abajo = True
        elif abajo:
            return dia
    return None


def informe(semillas: int, p: dict, guardar_csv: bool) -> None:
    nombres = list(perfiles(p))
    corridas = {n: correr(n, semillas, p) for n in nombres}
    filas = {n: resumen(n, corridas[n], p) for n in nombres}
    dias = p["temporada"]["dias"]

    print(f"\nTemporada de {dias} días · {semillas} corrida(s) por perfil · "
          f"cola de {'/'.join(map(str, p['cuartel']['lugares_cola']))} lugares según el cuartel\n")
    imprimir_tabla(list(filas.values()))
    print("  * no todas las corridas llegaron al nivel 8")
    print("  en equipo: lo que costaron las armas y herramientas (el patrimonio suma la mitad, su reventa)")

    intensivo = filas["intensivo"]["patrimonio"]
    print("\nCondiciones de salida de la fase 0")
    r = filas["casual"]["patrimonio"] / intensivo
    print(f"  {'✓' if r >= 0.85 else '✗'} casual / intensivo = {r:.0%} (mínimo 85%)")
    reales = ("intensivo", "casual", "casual_1")  # la IA queda fuera; trabajos e inversión son extremos
    huecos = {n: filas[n]["hueco"] for n in reales}
    peor = max(huecos, key=huecos.get)
    print(f"  {'✓' if huecos[peor] <= 2 else '✗'} hueco máximo sin poder mejorar: "
          f"{huecos[peor]:.1f} días ({peor}; máximo 2)")
    t, i = filas["trabajos"]["serie"], filas["inversion"]["serie"]
    dia_cruce = cruce(t, i) or cruce(i, t)
    limite = dias * 3 / 4
    if dia_cruce is None:
        print("  ✗ los caminos de trabajos e inversión no se cruzan")
    else:
        print(f"  {'✓' if dia_cruce <= limite else '✗'} trabajos e inversión se cruzan el día "
              f"{dia_cruce} (antes del {limite:.1f})")
    casual = filas["casual"]
    ok = casual["sin_n8"] == 0
    print(f"  {'✓' if ok else '✗'} el casual desbloquea los niveles 4 y 8 "
          f"(días {casual['dia_n4']:.1f} y {casual['dia_n8']:.1f})")
    r1 = filas["casual_1"]["patrimonio"] / intensivo
    print(f"  {'✓' if r1 >= 0.75 else '✗'} casual_1 / intensivo = {r1:.0%} (una entrada por día; mínimo 75%)")
    print(f"  · ia / casual = {filas['ia']['patrimonio'] / casual['patrimonio']:.0%} "
          f"(el diseño apunta a 75%)")

    if guardar_csv:
        SALIDAS.mkdir(exist_ok=True)
        ruta = SALIDAS / "patrimonio_diario.csv"
        with open(ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["dia"] + nombres)
            for d in range(dias):
                w.writerow([d + 1] + [round(filas[n]["serie"][d]) for n in nombres])
        print(f"\nSerie diaria guardada en {ruta}")


def experimento_cola(valores: list[int], semillas: int, p: dict) -> None:
    print("\nExperimento: lugares en la cola\n")
    print(f"{'lugares':>8}{'intensivo':>12}{'casual':>12}{'casual_1':>12}{'casual %':>10}{'casual_1 %':>12}")
    for n in valores:
        q = con_cola(p, n)
        pat = {k: media(r.patrimonio for r in correr(k, semillas, q))
               for k in ("intensivo", "casual", "casual_1")}
        print(f"{n:>8}{pat['intensivo']:>12,.0f}{pat['casual']:>12,.0f}{pat['casual_1']:>12,.0f}"
              f"{pat['casual'] / pat['intensivo']:>10.0%}{pat['casual_1'] / pat['intensivo']:>12.0%}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Simulación de temporada de Blot (fase 0)")
    ap.add_argument("--semillas", type=int, default=5, help="temporadas por perfil (default 5)")
    ap.add_argument("--cola", type=str, help="lista de lugares de cola a comparar, ej. 1,3,5")
    ap.add_argument("--csv", action="store_true", help="guardar la serie diaria en salidas/")
    ap.add_argument("--pvp", action="store_true",
                    help="mundo compartido: todos en el mismo servidor, con y sin PvP")
    ap.add_argument("--guardia", action="store_true",
                    help="cuántos golpes gana el guardia de un casual, solo y con la banda")
    ap.add_argument("--tope", type=int, help="con --pvp: peleas por atacante por día (experimento)")
    ap.add_argument("--param", action="append", default=[], metavar="SECCION.CLAVE=VALOR",
                    help="probar otro valor sin tocar parametros.toml (se puede repetir)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows no siempre usa UTF-8
    p = cargar()
    if args.param:
        cambios = {}
        for texto in args.param:
            ruta, valor = texto.split("=", 1)
            cambios[ruta] = tomllib.loads(f"v = {valor}")["v"]
        p = con_cambios(p, cambios)
        print("Parámetros cambiados:", ", ".join(args.param))
    if args.guardia:
        t = tasas_guardia(p)
        print(f"Guardia contra una banda de su nivel: solo gana {t['solo']:.0%} (meta 40%), "
              f"con la banda {t['con_banda']:.0%} (meta 60%)")
    elif args.pvp:
        informe_pvp(args.semillas, p, args.tope)
    elif args.cola:
        experimento_cola([int(x) for x in args.cola.split(",")], args.semillas, p)
    else:
        informe(args.semillas, p, args.csv)


if __name__ == "__main__":
    main()
