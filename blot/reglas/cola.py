"""Motor de los trabajos: arrancar, resolver imprevistos y terminar.

No tiene acciones del jugador ni llama a `avanzar`: lo usa `tiempo.avanzar`
para procesar los eventos en orden. Las acciones están en `trabajos.py`.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import datetime, timedelta

from blot.reglas import progresion
from blot.reglas.produccion import multiplicador_ingresos
from blot.reglas.estado import JEFE, AccionInvalida, ImprevistoPlan, Jugador, Resolucion, Trabajo

_EPS_ENERGIA = 1e-6
SEGUNDO = timedelta(seconds=1)


# --- Catálogo ------------------------------------------------------------


def datos(nombre: str, p: dict) -> dict:
    catalogo = p["trabajos"]["catalogo"]
    if nombre not in catalogo:
        raise AccionInvalida(f"no existe el trabajo «{nombre}»")
    return catalogo[nombre]


def indice(nombre: str, p: dict) -> int:
    """Posición del nivel del trabajo en las listas de parámetros (nivel 1 → 0)."""
    return datos(nombre, p)["nivel"] - 1


def miembros_necesarios(nombre: str, p: dict) -> int:
    return p["trabajos"]["miembros_por_nivel"][indice(nombre, p)]


def costo_energia(nombre: str, p: dict) -> int:
    return p["trabajos"]["energia_por_nivel"][indice(nombre, p)]


def tabla_objetos(nombre: str, p: dict) -> list[tuple[str, float]]:
    """Objetos que puede dar el trabajo al salir bien, con su chance."""
    tabla = list(datos(nombre, p).get("objetos", {}).items())
    tabla.append(("adrenalina", p["trabajos"]["adrenalina_por_nivel"][indice(nombre, p)]))
    return tabla


def escalon(j: Jugador, nombre: str, p: dict) -> int:
    """Maestría del trabajo: 0 sin escalón, 1 bronce, 2 plata, 3 oro."""
    veces = j.maestria.get(nombre, 0)
    i = indice(nombre, p)
    return sum(veces >= p["maestria"][e][i] for e in ("bronce", "plata", "oro"))


def cumple_requisito(j: Jugador, nombre: str, p: dict) -> bool:
    requisito = datos(nombre, p).get("requiere")
    if requisito is None:
        return True
    if requisito == "arma_de_fuego":
        armas = p["armas"]["catalogo"]
        return any(
            j.inventario.get(a, 0) > 0 for a, d in armas.items() if d["linea"] != "blanca"
        )
    return j.inventario.get(requisito, 0) > 0


# --- Banda y cola --------------------------------------------------------


def en_curso(j: Jugador) -> list[Trabajo]:
    return [t for t in j.trabajos if t.inicio is not None]


def en_cola(j: Jugador) -> list[Trabajo]:
    return [t for t in j.trabajos if t.inicio is None]


def tamano_banda(j: Jugador) -> int:
    return 1 + len(j.secuaces)  # el jefe más los secuaces


def miembros_libres(j: Jugador, t: datetime) -> list[int]:
    """Miembros disponibles, primero los secuaces: el jefe sale último."""
    ocupados = {m for tr in en_curso(j) for m in tr.miembros}
    libres = [s.id for s in j.secuaces if s.id not in ocupados and not s.herido(t)]
    if JEFE not in ocupados:
        libres.append(JEFE)
    return libres


def buscar(j: Jugador, trabajo_id: int) -> Trabajo:
    for tr in j.trabajos:
        if tr.id == trabajo_id:
            return tr
    raise AccionInvalida(f"no hay un trabajo con id {trabajo_id}")


def _con_trabajo(j: Jugador, tr: Trabajo) -> Jugador:
    return replace(j, trabajos=tuple(tr if x.id == tr.id else x for x in j.trabajos))


def _sin_trabajo(j: Jugador, trabajo_id: int) -> Jugador:
    return replace(j, trabajos=tuple(x for x in j.trabajos if x.id != trabajo_id))


def lugares_cola(j: Jugador, p: dict) -> int:
    """Lugares de la cola (los que esperan; los que están en curso no cuentan). Crece con el cuartel."""
    return p["cuartel"]["lugares_cola"][j.cuartel - 1]


def estado_cabeza(j: Jugador, t: datetime, p: dict) -> tuple[str, datetime | None] | None:
    """Qué le pasa al primero de la cola (la cola es FIFO estricta).

    ("arranca", None): puede arrancar ya.
    ("descartar", None): ya no se puede hacer (perdió el requisito).
    ("energia", cuando): espera energía; `cuando` es el momento en que alcanza
        para el trabajo sin bajar de la reserva del jugador.
    ("reserva", None): con la reserva fijada no alcanza nunca (costo + reserva
        pasa el máximo de energía); espera que el jugador la baje.
    ("miembros", None): espera que vuelva o se cure alguien.
    None: la cola está vacía.
    """
    cola = en_cola(j)
    if not cola:
        return None
    tr = cola[0]
    necesarios = miembros_necesarios(tr.nombre, p)
    if not cumple_requisito(j, tr.nombre, p) or necesarios > tamano_banda(j):
        return ("descartar", None)
    if len(miembros_libres(j, t)) < necesarios:
        return ("miembros", None)
    # La reserva de energía: lo que el jugador guarda para mejoras.
    necesaria = costo_energia(tr.nombre, p) + j.reserva_energia
    if j.energia >= necesaria - _EPS_ENERGIA:
        return ("arranca", None)
    if necesaria > progresion.energia_maxima(j, p) + _EPS_ENERGIA:
        return ("reserva", None)
    horas = (necesaria - j.energia) / progresion.recarga_energia(j, p)
    cuando = j.actualizado + timedelta(hours=horas)
    # Redondear hacia arriba al segundo, en tiempo absoluto: así el momento es
    # el mismo sin importar desde dónde se calculó.
    if cuando.microsecond:
        cuando = cuando.replace(microsecond=0) + SEGUNDO
    return ("energia", cuando)


def arrancar(j: Jugador, tr: Trabajo, t: datetime, p: dict) -> Jugador:
    """Cobra la energía, ocupa a la banda y fija la duración."""
    i = indice(tr.nombre, p)
    miembros = tuple(miembros_libres(j, t)[: miembros_necesarios(tr.nombre, p)])
    lo, hi = p["trabajos"]["duracion_minutos"][i]
    minutos = lo + tr.dados.duracion * (hi - lo)
    if escalon(j, tr.nombre, p) >= 1:
        minutos *= 1 + p["maestria"]["duracion_bronce"]
    if tr.acelerado:
        minutos = p["bienvenida"]["minutos_primer_trabajo"]
    tr = replace(tr, inicio=t, duracion_base=minutos / 60, miembros=miembros)
    esperas = j.esperas
    d = datos(tr.nombre, p)
    if d.get("contextual"):
        esperas = {**esperas, tr.nombre: t + timedelta(hours=d["espera_horas"])}
    j = replace(j, energia=max(0.0, j.energia - costo_energia(tr.nombre, p)), esperas=esperas)
    return _con_trabajo(j, tr)


# --- Imprevistos ---------------------------------------------------------


def imprevisto_pendiente(
    tr: Trabajo, p: dict
) -> tuple[ImprevistoPlan, datetime, datetime] | None:
    """El próximo imprevisto sin resolver: (plan, aparición, vencimiento).

    Aparecen de a uno: el segundo no salta hasta que se resolvió el primero.
    """
    k = len(tr.resueltos)
    if tr.inicio is None or k >= len(tr.dados.imprevistos):
        return None
    plan = tr.dados.imprevistos[k]
    aparicion = tr.inicio + timedelta(hours=plan.momento * tr.duracion_base)
    if tr.resueltos:
        aparicion = max(aparicion, tr.resueltos[-1].cuando)
    vence = aparicion + timedelta(minutes=p["imprevistos"]["ventana_minutos"])
    return plan, aparicion, vence


def conoce_objeto(j: Jugador, tr: Trabajo, tipo: str, p: dict) -> bool:
    """Si ya sabe qué objeto resuelve el imprevisto: por la libreta o por el oro."""
    return tipo in j.libreta or escalon(j, tr.nombre, p) >= 3


def puede_usar_objeto(j: Jugador, tr: Trabajo, tipo: str, p: dict) -> bool:
    objeto = p["imprevistos"]["tipos"][tipo]["objeto"]
    return conoce_objeto(j, tr, tipo, p) and j.inventario.get(objeto, 0) > 0


def resolver(j: Jugador, trabajo_id: int, opcion: str, cuando: datetime, p: dict) -> Jugador:
    """Aplica la opción elegida al imprevisto pendiente del trabajo."""
    tr = buscar(j, trabajo_id)
    pendiente = imprevisto_pendiente(tr, p)
    assert pendiente is not None, "no hay imprevisto pendiente"
    plan = pendiente[0]
    datos_imp = p["imprevistos"]["tipos"][plan.tipo]
    inventario = j.inventario
    if opcion == "arriesgada":
        bien = plan.dado_riesgo < datos_imp["riesgo"]
        efecto = datos_imp["bien" if bien else "mal"]
    elif opcion == "segura":
        bien, efecto = True, datos_imp["segura"]
    elif opcion == "objeto":
        objeto = datos_imp["objeto"]
        inventario = {**inventario, objeto: inventario[objeto] - 1}
        bien, efecto = True, datos_imp["con_objeto"]
    else:
        raise AccionInvalida(f"opción desconocida: «{opcion}»")

    heridos = tr.heridos
    if efecto.get("herido"):
        k = min(int(plan.dado_herido * len(tr.miembros)), len(tr.miembros) - 1)
        heridos = heridos + (tr.miembros[k],)
    if efecto.get("cura") and heridos:
        heridos = heridos[:-1]
    tr = replace(
        tr,
        extra_tiempo=tr.extra_tiempo + efecto.get("tiempo", 0.0),
        extra_botin=tr.extra_botin + efecto.get("botin", 0.0),
        heridos=heridos,
        resueltos=tr.resueltos + (Resolucion(plan.tipo, opcion, bien, cuando),),
    )
    j = _con_trabajo(replace(j, inventario=inventario), tr)
    if efecto.get("cancela"):
        j = terminar(j, tr, cuando, p, cancelado=True)
    return j


# --- Final ---------------------------------------------------------------


def terminar(j: Jugador, tr: Trabajo, t: datetime, p: dict, *, cancelado: bool = False) -> Jugador:
    """La banda vuelve: heridos, libreta y, si no se canceló, éxito o fracaso."""
    j = _sin_trabajo(j, tr.id)

    # Heridos: los secuaces quedan fuera unas horas; el jefe pierde salud.
    horas = timedelta(hours=p["secuaces"]["horas_recuperacion_herido"])
    secuaces = tuple(
        replace(s, herido_hasta=t + horas) if s.id in tr.heridos else s for s in j.secuaces
    )
    salud = j.salud - p["imprevistos"]["herida_jefe"] * tr.heridos.count(JEFE)
    # Un secuaz deja la pista en la libreta de cada imprevisto que apareció.
    libreta = j.libreta | {r.tipo for r in tr.resueltos}
    j = replace(j, secuaces=secuaces, salud=max(0.0, salud), libreta=libreta)
    if cancelado:
        return j

    i = indice(tr.nombre, p)
    nivel_maestria = escalon(j, tr.nombre, p)
    chance = p["trabajos"]["exito_por_nivel"][i]
    if nivel_maestria >= 3:
        chance += p["maestria"]["exito_oro"]
    respeto = p["respeto"]["trabajo"][i]

    if tr.dados.exito >= chance and not tr.acelerado:  # el de la bienvenida siempre sale bien
        return progresion.sumar_respeto(j, respeto * p["respeto"]["fracaso"], p)

    lo, hi = p["trabajos"]["botin_por_nivel"][i]
    multiplicador = 1 + tr.extra_botin
    if nivel_maestria >= 2:
        multiplicador += p["maestria"]["botin_plata"]
    multiplicador *= multiplicador_ingresos(j, p)
    botin = max(0, math.floor((lo + tr.dados.botin * (hi - lo)) * multiplicador))
    inventario = dict(j.inventario)
    for (objeto, chance_objeto), dado in zip(tabla_objetos(tr.nombre, p), tr.dados.objetos):
        if dado < chance_objeto:
            inventario[objeto] = inventario.get(objeto, 0) + 1
    maestria = {**j.maestria, tr.nombre: j.maestria.get(tr.nombre, 0) + 1}
    j = replace(j, sucio=j.sucio + botin, inventario=inventario, maestria=maestria)
    return progresion.sumar_respeto(j, respeto, p)


# --- Eventos -------------------------------------------------------------


def proximo_evento(j: Jugador, p: dict) -> datetime | None:
    """El próximo momento en que pasa algo con los trabajos (puede ser ya)."""
    candidatos = []
    for tr in en_curso(j):
        candidatos.append(tr.fin)
        pendiente = imprevisto_pendiente(tr, p)
        if pendiente is not None:
            candidatos.append(pendiente[2])
    for s in j.secuaces:
        if s.herido(j.actualizado):
            candidatos.append(s.herido_hasta)
    cabeza = estado_cabeza(j, j.actualizado, p)
    if cabeza is not None:
        tipo, cuando = cabeza
        if tipo in ("arranca", "descartar"):
            candidatos.append(j.actualizado)
        elif tipo == "energia":
            candidatos.append(cuando)
    return min(candidatos, default=None)


def aplicar_eventos(j: Jugador, t: datetime, p: dict) -> Jugador:
    """Procesa todo lo que vence en `t`: imprevistos, finales y arranques."""
    hubo_cambio = True
    while hubo_cambio:
        hubo_cambio = False
        for tr in en_curso(j):
            pendiente = imprevisto_pendiente(tr, p)
            if pendiente is not None and (pendiente[2] <= t or tr.fin <= t):
                # Sin respuesta (o el trabajo ya termina): se aplica la segura.
                j = resolver(j, tr.id, "segura", min(pendiente[2], t), p)
                hubo_cambio = True
                break
            if tr.fin <= t:
                j = terminar(j, tr, t, p)
                hubo_cambio = True
                break

    while (cabeza := estado_cabeza(j, t, p)) is not None:
        tipo, _ = cabeza
        if tipo == "arranca":
            j = arrancar(j, en_cola(j)[0], t, p)
        elif tipo == "descartar":
            j = _sin_trabajo(j, en_cola(j)[0].id)
        else:
            break
    return j
