"""Qué cambió en un jugador entre dos momentos, en palabras.

Sirve para el registro del panel: después de cada acción de un jugador y de
cada sesión de la IA se compara el antes (llevado a la misma hora) con el
después. Así el registro dice qué compró, qué encoló o qué mejoró cada uno
sin que cada regla tenga que avisarlo, y vale igual para personas e IA.
"""

from __future__ import annotations

from blot.reglas.estado import TIPOS_NEGOCIO, Jugador

NEGOCIO = {"deposito": "depósito", "punto_de_venta": "punto de venta", "lavadero": "lavadero"}


def _plata(n: float) -> str:
    signo = "+" if n > 0 else "−"
    return f"{signo}${abs(round(n)):,}".replace(",", ".")


def describir(antes: Jugador, despues: Jugador) -> list[str]:
    """Los cambios, de lo más importante a lo menos. Los dos deben estar a la misma hora."""
    c: list[str] = []
    a, d = antes, despues

    # Negocios y cuartel
    for t in TIPOS_NEGOCIO:
        na, nd = a.negocio(t), d.negocio(t)
        if nd is None:
            continue
        if na is None:
            c.append(f"abrió el {NEGOCIO[t]}")
            continue
        if nd.nivel > na.nivel:
            c.append(f"subió el {NEGOCIO[t]} a nivel {nd.nivel}")
        if nd.tiene_guardia and not na.tiene_guardia:
            c.append(f"puso guardia en el {NEGOCIO[t]}")
        elif na.tiene_guardia and not nd.tiene_guardia:
            c.append(f"sacó el guardia del {NEGOCIO[t]}")
        if nd.guardia_arma != na.guardia_arma and nd.tiene_guardia:
            c.append(f"armó al guardia del {NEGOCIO[t]} con {nd.guardia_arma or 'nada'}")
    if d.cuartel > a.cuartel:
        c.append(f"subió el cuartel a nivel {d.cuartel}")

    # Banda
    ids_antes = {s.id for s in a.secuaces}
    for s in d.secuaces:
        if s.id not in ids_antes:
            c.append(f"contrató a {s.nombre or f'un secuaz ({s.id})'}")
    heridos_antes = {s.id for s in a.secuaces if s.herido(a.actualizado)}
    for s in d.secuaces:
        if s.id in heridos_antes and not s.herido(d.actualizado):
            c.append(f"curó a {s.nombre or f'el secuaz {s.id}'}")
    for miembro in sorted(set(a.equipo) | set(d.equipo)):
        if a.equipo.get(miembro) != d.equipo.get(miembro):
            quien = "el jefe" if miembro == 0 else f"el miembro {miembro}"
            c.append(f"le dio a {quien} {d.equipo.get(miembro) or 'nada'}")

    # Inventario
    for art in sorted(set(a.inventario) | set(d.inventario)):
        dif = d.inventario.get(art, 0) - a.inventario.get(art, 0)
        if dif:
            c.append(f"{'+' if dif > 0 else '−'}{abs(dif)} {art}")

    # Trabajos
    ids_antes = {t.id for t in a.trabajos}
    ids_despues = {t.id for t in d.trabajos}
    for t in d.trabajos:
        if t.id not in ids_antes:
            c.append(f"encoló {t.nombre}")
    for t in a.trabajos:
        if t.id not in ids_despues:
            c.append(f"sacó {t.nombre} de la cola")
    resueltos_antes = {(t.id, r.tipo) for t in a.trabajos for r in t.resueltos}
    for t in d.trabajos:
        for r in t.resueltos:
            if (t.id, r.tipo) not in resueltos_antes:
                c.append(f"imprevisto {r.tipo} en {t.nombre}: {r.opcion}, "
                         f"{'salió bien' if r.salio_bien else 'salió mal'}")
    if d.reserva_energia != a.reserva_energia:
        c.append(f"reserva de energía en {d.reserva_energia:g}")

    # Defensa, identidad
    if d.defensa != a.defensa:
        reglas = ", ".join(f"{r.condicion} → {r.accion}" for r in d.defensa) or "ninguna"
        c.append(f"defensa: {reglas}")
    if d.nombre != a.nombre:
        c.append(f"se llama «{d.nombre}»")

    # Plata, barras y progreso
    if d.sucio != a.sucio:
        c.append(f"sucio {_plata(d.sucio - a.sucio)}")
    if d.limpio != a.limpio:
        c.append(f"limpio {_plata(d.limpio - a.limpio)}")
    if round(d.energia) != round(a.energia):
        c.append(f"energía {round(d.energia - a.energia):+d}")
    if round(d.salud) != round(a.salud):
        c.append(f"salud {round(d.salud - a.salud):+d}")
    if d.nivel > a.nivel:
        c.append(f"subió a nivel {d.nivel}")
    return c


def foto(j: Jugador) -> dict:
    """Los números de un jugador en un momento: van con cada evento para analizarlos después."""
    return {"sucio": j.sucio, "limpio": j.limpio, "energia": round(j.energia, 1),
            "salud": round(j.salud, 1), "nivel": j.nivel, "respeto": j.respeto}
