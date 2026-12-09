"""Informe del mundo compartido: la misma temporada con y sin PvP."""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import timedelta

from blot.sim.mundo import MEZCLA, Mundo, simular_mundo
from blot.sim.simulacion import INICIO, cierre_del_dia

REALES = ("intensivo", "casual", "casual_1")  # la condición del hueco deja afuera a la IA


def _media(valores) -> float:
    valores = list(valores)
    return statistics.mean(valores) if valores else 0.0


def resumen(mundos: list[Mundo], p: dict) -> dict[str, dict]:
    """Promedios por perfil (por jugador) sobre todas las corridas."""
    dias = p["temporada"]["dias"]
    inicio = INICIO + timedelta(hours=p["temporada"]["horario_servidor"][0])
    fin = cierre_del_dia(dias, p)
    filas: dict[str, dict] = {}
    for perfil in MEZCLA:
        habitantes = [(m, h) for m in mundos for h in m.habitantes.values()
                      if h.perfil.nombre == perfil]
        if not habitantes:
            continue
        ids = {(id(m), h.id) for m, h in habitantes}
        iniciadas = [c for m in mundos for c in m.combates if (id(m), c.atacante) in ids]
        recibidas = [c for m in mundos for c in m.combates if (id(m), c.defensor) in ids]
        n = len(habitantes)
        ganadas = [c for c in iniciadas if c.final == "gana_atacante"]
        perdidas_def = [c for c in recibidas if c.botin > 0]
        filas[perfil] = {
            "patrimonio": _media(h.res.patrimonio for _, h in habitantes),
            "equipo": _media(h.res.dias[-1]["equipo"] for _, h in habitantes),
            "peleas_dia": len(iniciadas) / n / dias,
            "ganadas": len(ganadas) / len(iniciadas) if iniciadas else 0.0,
            "golpes": sum(c.tipo == "golpe" for c in iniciadas) / len(iniciadas) if iniciadas else 0.0,
            "botin_atk": sum(c.botin for c in iniciadas) / n,
            "botin_def": -sum(c.botin for c in recibidas) / n,
            "recibidas_dia": len(recibidas) / n / dias,
            "perdidas_dia": len(perdidas_def) / n / dias,
            "hueco": max(h.res.hueco_maximo(inicio, fin) for _, h in habitantes),
        }
    return filas


def _peor_dia(mundos: list[Mundo], perfil: str) -> tuple[int, str]:
    """La mayor plata que perdió en un día un jugador del perfil, como defensor."""
    peor = (0, "")
    for m in mundos:
        por_dia: dict[tuple[str, object], int] = defaultdict(int)
        for c in m.combates:
            if c.perfil_defensor == perfil and c.botin > 0:
                por_dia[(c.defensor, c.cuando.date())] += c.botin
        for (id_, _), monto in por_dia.items():
            peor = max(peor, (monto, id_))
    return peor


def informe_pvp(semillas: int, p: dict, tope: int | None = None) -> None:
    dias = p["temporada"]["dias"]
    con = [simular_mundo(semilla=s, params=p, tope_diario=tope) for s in range(semillas)]
    sin = [simular_mundo(semilla=s, params=p, pvp=False) for s in range(semillas)]
    f_con, f_sin = resumen(con, p), resumen(sin, p)
    jugadores = sum(MEZCLA.values())
    peleas = _media(len(m.combates) for m in con)

    print(f"\nMundo compartido: {jugadores} jugadores "
          f"({', '.join(f'{n} {k}' for k, n in MEZCLA.items())}) · {dias} días · "
          f"{semillas} corrida(s)" + (f" · tope experimental de {tope} peleas por día" if tope else ""))
    print(f"Peleas por temporada: {peleas:,.0f}\n")
    print(f"{'perfil':<11}{'sin PvP':>10}{'con PvP':>10}{'cambio':>8}{'equipo':>9}"
          f"{'peleas/d':>10}{'ganadas':>9}{'golpes':>8}{'botín atk':>11}{'botín def':>11}"
          f"{'recibe/d':>10}{'pierde/d':>10}")
    for perfil, f in f_con.items():
        s = f_sin[perfil]["patrimonio"]
        print(f"{perfil:<11}{s:>10,.0f}{f['patrimonio']:>10,.0f}{f['patrimonio'] / s - 1:>8.0%}"
              f"{f['equipo']:>9,.0f}{f['peleas_dia']:>10.1f}{f['ganadas']:>9.0%}{f['golpes']:>8.0%}"
              f"{f['botin_atk']:>11,.0f}{f['botin_def']:>11,.0f}{f['recibidas_dia']:>10.1f}"
              f"{f['perdidas_dia']:>10.1f}")
    print("  botín atk / def: plata neta por jugador en la temporada, atacando y defendiendo")
    print("  equipo: lo que costaron armas y herramientas (el patrimonio suma la mitad, su reventa)")

    print("\nCondiciones de salida con PvP")
    r = f_con["casual"]["patrimonio"] / f_con["intensivo"]["patrimonio"]
    print(f"  {'✓' if r >= 0.85 else '✗'} casual / intensivo = {r:.0%} (mínimo 85%; "
          f"sin PvP {f_sin['casual']['patrimonio'] / f_sin['intensivo']['patrimonio']:.0%})")
    huecos = {k: f_con[k]["hueco"] for k in REALES if k in f_con}
    peor = max(huecos, key=huecos.get)
    print(f"  {'✓' if huecos[peor] <= 2 else '✗'} hueco máximo sin poder mejorar: "
          f"{huecos[peor]:.1f} días ({peor}; máximo 2)")
    r1 = f_con["casual_1"]["patrimonio"] / f_con["intensivo"]["patrimonio"]
    print(f"  · casual_1 / intensivo = {r1:.0%} (con PvP; la condición de 75% es sin PvP)")
    monto, quien = _peor_dia(con, "casual_1")
    print(f"  · lo más que perdió un casual_1 en un día: ${monto:,} ({quien})")
