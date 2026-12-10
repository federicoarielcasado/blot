"""La organización de cada jugador: nombre y emblema.

El emblema se arma con listas cerradas (marco, símbolo o iniciales, color y
estilo), así que no hace falta moderarlo. Cada combinación es única por
servidor y temporada: la primera organización que la elige se la queda. El
servidor pasa lo que ya está ocupado. Se puede cambiar nombre o emblema una
vez gratis por temporada; el nombre anterior queda a la vista.
"""

from __future__ import annotations

import random
import unicodedata
from dataclasses import replace
from datetime import datetime

from blot.reglas.estado import AccionInvalida, Emblema, Jugador
from blot.reglas.parametros import cargar


def clave(nombre: str) -> str:
    """Para comparar nombres: sin tildes, mayúsculas ni espacios de más."""
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.casefold().split())


def validar_nombre(nombre: str, ocupados: set[str], p: dict) -> str:
    """Devuelve el nombre prolijo, o falla si no sirve o ya lo tiene otra organización."""
    nombre = " ".join(nombre.split())
    minimo, maximo = p["organizacion"]["largo_nombre"]
    if not minimo <= len(nombre) <= maximo:
        raise AccionInvalida(f"el nombre tiene que tener entre {minimo} y {maximo} letras")
    if not all(c.isalnum() or c in " '-." for c in nombre):
        raise AccionInvalida("el nombre solo puede tener letras, números, espacios y ' - .")
    if clave(nombre) in {clave(o) for o in ocupados}:
        raise AccionInvalida("ese nombre ya lo tiene otra organización")
    return nombre


def validar_emblema(e: Emblema, ocupados: set[Emblema], p: dict) -> Emblema:
    """Devuelve el emblema normalizado, o falla si no es válido o ya está tomado."""
    o = p["organizacion"]
    if e.marco not in o["marcos"]:
        raise AccionInvalida(f"marco desconocido: «{e.marco}»")
    if e.color not in o["colores"]:
        raise AccionInvalida(f"color desconocido: «{e.color}»")
    if e.estilo not in o["estilos"]:
        raise AccionInvalida(f"estilo desconocido: «{e.estilo}»")
    if (e.simbolo is None) == (e.iniciales is None):
        raise AccionInvalida("el emblema lleva un símbolo o unas iniciales, uno de los dos")
    if e.simbolo is not None and e.simbolo not in o["simbolos"]:
        raise AccionInvalida(f"símbolo desconocido: «{e.simbolo}»")
    if e.iniciales is not None:
        iniciales = e.iniciales.strip().upper()
        minimo, maximo = o["largo_iniciales"]
        if not (minimo <= len(iniciales) <= maximo and iniciales.isalpha() and iniciales.isascii()):
            raise AccionInvalida(f"las iniciales son de {minimo} o {maximo} letras")
        if (iniciales in o["iniciales_prohibidas"]
                or any(g in iniciales for g in o["iniciales_prohibidas_dentro"])):
            raise AccionInvalida("esas iniciales no se pueden usar")
        e = replace(e, iniciales=iniciales)
    if e in ocupados:
        raise AccionInvalida("ese emblema ya lo tiene otra organización")
    return e


def fundar(
    j: Jugador,
    nombre: str,
    emblema: Emblema,
    ahora: datetime,
    *,
    nombres_ocupados: set[str] = frozenset(),
    emblemas_ocupados: set[Emblema] = frozenset(),
    retrato: str | None = None,
    params: dict | None = None,
) -> Jugador:
    """Crea la organización: paso 3 de la bienvenida. El jefe elige además su retrato."""
    p = params or cargar()
    if j.nombre:
        raise AccionInvalida("ya tenés una organización")
    if retrato is not None and retrato not in p["organizacion"]["retratos_jugador"]:
        raise AccionInvalida("ese retrato no existe")
    return replace(j, nombre=validar_nombre(nombre, nombres_ocupados, p),
                   emblema=validar_emblema(emblema, emblemas_ocupados, p),
                   retrato=retrato if retrato is not None else j.retrato)


def cambiar_identidad(
    j: Jugador,
    ahora: datetime,
    *,
    nombre: str | None = None,
    emblema: Emblema | None = None,
    nombres_ocupados: set[str] = frozenset(),
    emblemas_ocupados: set[Emblema] = frozenset(),
    params: dict | None = None,
) -> Jugador:
    """Cambia nombre, emblema o los dos. Gasta el cambio gratis de la temporada."""
    p = params or cargar()
    if not j.nombre:
        raise AccionInvalida("primero hay que fundar la organización")
    if nombre is None and emblema is None:
        raise AccionInvalida("no hay nada para cambiar")
    if j.cambios_identidad >= p["organizacion"]["cambios_gratis"]:
        raise AccionInvalida("ya usaste el cambio de esta temporada")
    cambios: dict = {"cambios_identidad": j.cambios_identidad + 1}
    if nombre is not None:
        otros = {n for n in nombres_ocupados if clave(n) != clave(j.nombre)}
        cambios["nombre"] = validar_nombre(nombre, otros, p)
        cambios["nombre_anterior"] = j.nombre  # nadie se camufla después de atacar
    if emblema is not None:
        cambios["emblema"] = validar_emblema(emblema, emblemas_ocupados - {j.emblema}, p)
    return replace(j, **cambios)


def emblema_al_azar(rng: random.Random, ocupados: set[Emblema], p: dict) -> Emblema:
    """Un emblema con símbolo que nadie tiene: para la IA."""
    o = p["organizacion"]
    libres = [
        Emblema(m, c, e, simbolo=s)
        for m in o["marcos"] for c in o["colores"] for e in o["estilos"] for s in o["simbolos"]
        if Emblema(m, c, e, simbolo=s) not in ocupados
    ]
    if not libres:
        raise AccionInvalida("no quedan emblemas libres")
    return rng.choice(libres)


def identidad_ia(
    j: Jugador,
    rng: random.Random,
    *,
    nombres_ocupados: set[str] = frozenset(),
    emblemas_ocupados: set[Emblema] = frozenset(),
    params: dict | None = None,
) -> Jugador:
    """Nombre de organización local, emblema y retrato de líder al azar para un rival de la IA."""
    p = params or cargar()
    n = p["nombres"]
    tomados = {clave(x) for x in nombres_ocupados}
    nombres = [x for x in n["organizaciones"]["nombres"] if clave(x) not in tomados]
    nombres += [f"Los {a}" for a in n["secuaces"]["apellidos"] if clave(f"Los {a}") not in tomados]
    if not nombres:
        raise AccionInvalida("no quedan nombres para la IA")
    return replace(
        j,
        nombre=rng.choice(nombres),
        emblema=emblema_al_azar(rng, set(emblemas_ocupados), p),
        retrato=rng.choice(sorted(n["retratos"]["lideres"])),
    )
