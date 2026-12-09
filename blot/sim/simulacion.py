"""Simulación de una temporada con perfiles de jugador.

Cada perfil entra a ciertas horas (dentro del horario del servidor) y en cada
entrada juega una sesión con una política fija: cobrar, contestar
imprevistos, invertir, lavar y encolar trabajos. Usa exactamente las mismas
reglas que va a usar el servidor.

Por ahora no hay PvP entre perfiles: la simulación mide la economía y los
trabajos, que es lo que fijan las condiciones de salida de la fase 0.
"""

from __future__ import annotations

import copy
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from blot.reglas import cola
from blot.reglas.banda import armar_guardia, contratar_secuaz, equipar, lugares
from blot.reglas.economia import (
    abrir,
    avanzar,
    carga_disponible,
    cobrar,
    lavar,
    mejorar,
    mejorar_cuartel,
    nivel_maximo_negocio,
    patrimonio,
    poner_guardia,
)
from blot.reglas.estado import JEFE, TIPOS_NEGOCIO, AccionInvalida, Jugador, nuevo_jugador
from blot.reglas.mercado import comprar, costo, curar_secuaz, mejorar_arma, precio_secuaz, se_vende
from blot.reglas.parametros import cargar
from blot.reglas.produccion import capacidad_lavadero, produccion_deposito, ventas_punto
from blot.reglas.progresion import energia_maxima, recarga_energia
from blot.reglas.trabajos import abortar, disponibles, encolar, imprevistos_visibles, responder

INICIO = datetime(2027, 1, 4, tzinfo=timezone.utc)  # lunes; el día 1 arranca a la apertura
DIA = timedelta(days=1)


# --- Perfiles ------------------------------------------------------------


@dataclass(frozen=True)
class Perfil:
    """Cómo juega alguien: cuándo entra y qué prioriza.

    estrategia:
        «equilibrada»: invierte en la cadena y trabaja.
        «trabajos»: solo abre negocios y contrata; toda la energía va a trabajos.
        «inversion»: mejora todo lo que puede y no hace trabajos.
    horas: horas fijas de entrada; None = entre `entradas_ia` veces al día, al azar.
    """

    nombre: str
    horas: tuple[int, ...] | None
    estrategia: str = "equilibrada"
    imprevistos: str = "segura"
    entradas_ia: tuple[int, int] = (1, 3)
    es_ia: bool = False


def perfiles(params: dict) -> dict[str, Perfil]:
    abre, cierra = params["temporada"]["horario_servidor"]
    return {
        "intensivo": Perfil("intensivo", tuple(range(abre, cierra + 1))),
        "casual": Perfil("casual", (12, 21)),
        "casual_1": Perfil("casual_1", (21,)),
        "ia": Perfil("ia", None, es_ia=True),
        "trabajos": Perfil("trabajos", (12, 21), estrategia="trabajos"),
        "inversion": Perfil("inversion", (12, 21), estrategia="inversion"),
    }


def horas_del_dia(perfil: Perfil, rng: random.Random, params: dict) -> list[float]:
    if perfil.horas is not None:
        return list(perfil.horas)
    abre, cierra = params["temporada"]["horario_servidor"]
    cuantas = rng.randint(*perfil.entradas_ia)
    return sorted(abre + rng.random() * (cierra - abre) for _ in range(cuantas))


# --- Política de una sesión ----------------------------------------------


def _opciones_inversion(j: Jugador, estrategia: str, p: dict) -> list[tuple[str, str | None]]:
    """Inversiones en orden de prioridad para esta sesión."""
    ops: list[tuple[str, str | None]] = []
    if j.punto_de_venta is None:
        ops.append(("abrir", "punto_de_venta"))
    if j.lavadero is None and j.punto_de_venta is not None:
        ops.append(("abrir", "lavadero"))
    if len(j.secuaces) < lugares(j, p) and estrategia != "inversion":
        ops.append(("contratar", None))
    if estrategia != "inversion":
        ops += [("comprar", h) for h in _herramientas_faltantes(j, p)]
    if estrategia == "trabajos" or j.punto_de_venta is None:
        return ops
    # La cadena: primero el cuello de botella entre depósito y punto de venta.
    deposito = produccion_deposito(j.deposito.nivel, p)
    venta = ventas_punto(j.punto_de_venta.nivel, p)
    cadena = ["deposito", "punto_de_venta"] if deposito <= venta else ["punto_de_venta", "deposito"]
    ops += [("mejorar", t) for t in cadena]
    if j.lavadero is not None:
        ingreso_diario = min(deposito, venta) * 24 * p["economia"]["precio_caja"]
        if capacidad_lavadero(j.lavadero.nivel, p) < ingreso_diario:
            ops.insert(0 if estrategia == "inversion" else len(ops), ("mejorar", "lavadero"))
        else:
            ops.append(("mejorar", "lavadero"))
    if estrategia != "inversion" and len(j.secuaces) >= lugares(j, p):
        ops.append(("cuartel", None))
    if (estrategia == "equilibrada" and _proximo_armado(j, p) is not None
            and all(_costo(op, j, p) is None for op in ops)):
        ops.append(("armar", None))  # solo cuando no queda nada más: la plata sobrante va a armas
    return ops


def _herramientas_faltantes(j: Jugador, p: dict) -> list[str]:
    """Lo que piden los trabajos de nivel 3, en cuanto el nivel del jugador los habilita."""
    t = p["trabajos"]
    if j.nivel < t["nivel_jugador_desbloqueo"][-1]:
        return []
    armas = p["armas"]["catalogo"]
    faltan = []
    for d in t["catalogo"].values():
        r = d.get("requiere")
        if r is None or r in faltan:
            continue
        if r == "arma_de_fuego":
            if not any(j.inventario.get(a, 0) for a, x in armas.items() if x["linea"] != "blanca"):
                faltan.append(min((a for a, x in armas.items()
                                   if x["linea"] != "blanca" and "mejora_de" not in x),
                                  key=lambda a: armas[a]["precio"]))
        elif not j.inventario.get(r, 0):
            faltan.append(r)
    return faltan


def arma_objetivo(p: dict) -> str:
    """El arma con más poder; a igual poder, la que cuesta menos en total."""
    armas = p["armas"]["catalogo"]

    def total(a: str) -> int:
        base = armas[a].get("mejora_de")
        return armas[a]["precio"] + (total(base) if base else 0)

    return max(armas, key=lambda a: (armas[a]["poder"], -total(a)))


def _portadores(j: Jugador) -> list[tuple[str, object]]:
    """Quién puede llevar un arma: jefe, secuaces y guardias, en ese orden."""
    quien: list[tuple[str, object]] = [("miembro", JEFE)]
    quien += [("miembro", s.id) for s in j.secuaces]
    quien += [("guardia", t) for t in TIPOS_NEGOCIO if (n := j.negocio(t)) and n.tiene_guardia]
    return quien


def _arma_de(j: Jugador, quien: tuple[str, object]) -> str | None:
    clase, id_ = quien
    return j.equipo.get(id_) if clase == "miembro" else j.negocio(id_).guardia_arma


def _proximo_armado(j: Jugador, p: dict) -> tuple[tuple[str, object], str, str] | None:
    """(portador, acción, arma) del próximo paso para armar a todos con el arma objetivo."""
    objetivo = arma_objetivo(p)
    base = p["armas"]["catalogo"][objetivo].get("mejora_de")
    for quien in _portadores(j):
        actual = _arma_de(j, quien)
        if actual == objetivo:
            continue
        if base is not None and actual == base:
            return quien, "mejorar", base
        return quien, "comprar", base or objetivo
    return None


def _costo(op: tuple[str, str | None], j: Jugador, p: dict) -> tuple[int, str, int] | None:
    """(dinero, moneda, energía) de la operación, o None si ya no se puede hacer."""
    accion, tipo = op
    if accion == "abrir":
        return p["negocios"][tipo]["costo_apertura"], p["negocios"][tipo]["moneda_apertura"], 0
    if accion == "contratar":
        return p["secuaces"]["costo_contratacion"], "sucio", 0
    if accion == "comprar":
        return _precio_mercado(tipo, p)
    if accion == "armar":
        paso = _proximo_armado(j, p)
        if paso is None:
            return None
        _, que, arma = paso
        if que == "mejorar":
            arma = next(a for a, d in p["armas"]["catalogo"].items() if d.get("mejora_de") == arma)
        return p["armas"]["catalogo"][arma]["precio"], p["mercado"]["armero"]["moneda"], 0
    if accion == "cuartel":
        c = p["cuartel"]
        if j.cuartel >= c["niveles"]:
            return None
        return c["costo_mejora"][j.cuartel - 1], c["moneda_mejora"], c["energia_mejora"][j.cuartel - 1]
    n = j.negocio(tipo)
    if n is None or n.nivel >= nivel_maximo_negocio(p):
        return None
    m = next(m for m in p["mejoras"] if m["nivel"] == n.nivel + 1)
    return m["dinero"], m["moneda"], m["energia"]


def _costo_sucio(op: tuple[str, str | None], j: Jugador, p: dict) -> int:
    costo = _costo(op, j, p)
    return costo[0] if costo is not None and costo[1] == "sucio" else 0


def energia_reservada(j: Jugador, perfil: Perfil, p: dict) -> int:
    """Energía de la próxima inversión que ya alcanza en plata (0 si no hay)."""
    for op in _opciones_inversion(j, perfil.estrategia, p):
        costo = _costo(op, j, p)
        if costo is None:
            continue
        dinero, moneda, energia = costo
        if getattr(j, moneda) >= dinero:
            return energia
    return 0


def _horas_hasta_volver(perfil: Perfil, ahora: datetime, p: dict) -> float:
    """Cuánto falta para la próxima entrada del perfil (la IA, que entra al azar, asume 12 h)."""
    if perfil.horas is None:
        return 12.0
    hora = ahora.hour + ahora.minute / 60
    siguientes = [h for h in perfil.horas if h > hora]
    return (siguientes[0] if siguientes else perfil.horas[0] + 24) - hora


def _ejecutar(j: Jugador, op: tuple[str, str | None], ahora: datetime, p: dict) -> Jugador:
    accion, tipo = op
    if accion == "abrir":
        return abrir(j, tipo, ahora, params=p)
    if accion == "mejorar":
        return mejorar(j, tipo, ahora, params=p)
    if accion == "contratar":
        return contratar_secuaz(j, ahora, params=p)
    if accion == "comprar":
        return comprar(j, tipo, ahora, params=p)
    if accion == "armar":
        return _armar(j, ahora, p)
    return mejorar_cuartel(j, ahora, params=p)


def _precio_mercado(articulo: str, p: dict) -> tuple[int, str, int]:
    arma = p["armas"]["catalogo"].get(articulo)
    if arma is not None:
        return arma["precio"], p["mercado"]["armero"]["moneda"], 0
    return p["mercado"]["ferreteria"]["precios"][articulo], p["mercado"]["ferreteria"]["moneda"], 0


def _armar(j: Jugador, ahora: datetime, p: dict) -> Jugador:
    (clase, id_), que, arma = _proximo_armado(j, p)
    if que == "mejorar":
        return mejorar_arma(j, arma, ahora, params=p)
    j = comprar(j, arma, ahora, params=p)
    if clase == "miembro":
        return equipar(j, id_, arma, ahora, params=p)
    return armar_guardia(j, id_, arma, ahora, params=p)


def _alcanza_algo(j: Jugador, perfil: Perfil, p: dict) -> bool:
    """Le alcanzan la plata y la energía para mejorar algo (las armas también cuentan)."""
    for op in _opciones_inversion(j, perfil.estrategia, p) + [("armar", None)]:
        costo_op = _costo(op, j, p)
        if costo_op is None:
            continue
        dinero, moneda, energia = costo_op
        if getattr(j, moneda) >= dinero and j.energia >= energia:
            return True
    return False


def _invertir(j: Jugador, ahora: datetime, perfil: Perfil, p: dict,
              mejoras: list[datetime]) -> Jugador:
    for _ in range(50):
        for op in _opciones_inversion(j, perfil.estrategia, p):
            try:
                j = _ejecutar(j, op, ahora, p)
            except AccionInvalida:
                continue
            mejoras.append(ahora)
            break
        else:
            return j
    return j


def reserva(j: Jugador, perfil: Perfil, moneda: str, p: dict) -> int:
    """Lo que cuesta, en esa moneda, la próxima inversión que se paga con ella."""
    for op in _opciones_inversion(j, perfil.estrategia, p):
        costo_op = _costo(op, j, p)
        if costo_op is not None and costo_op[1] == moneda:
            return costo_op[0]
    return 0


def _lavar(j: Jugador, ahora: datetime, perfil: Perfil, p: dict) -> Jugador:
    """Lava lo que sobra después de guardar sucio para la próxima inversión que lo pide."""
    reserva = next(
        (c for op in _opciones_inversion(j, perfil.estrategia, p) if (c := _costo_sucio(op, j, p))),
        0,
    )
    guardias = sum(1 for t in TIPOS_NEGOCIO if (n := j.negocio(t)) and n.tiene_guardia)
    reserva += guardias * p["guardia"]["costo_diario"]  # el sueldo de mañana sale del sucio
    monto = min(carga_disponible(j, params=p), j.sucio - reserva)
    return lavar(j, monto, ahora, params=p) if monto > 0 else j


def _poner_guardias(j: Jugador, ahora: datetime, perfil: Perfil, p: dict) -> Jugador:
    """Con la cadena completa, un guardia en cada negocio (y vuelve a ponerlo si se fue)."""
    if perfil.estrategia != "equilibrada" or j.lavadero is None:
        return j
    for tipo in TIPOS_NEGOCIO:
        n = j.negocio(tipo)
        if n is not None and not n.tiene_guardia:
            try:
                j = poner_guardia(j, tipo, ahora, params=p)
            except AccionInvalida:
                break
    return j


def _medico(j: Jugador, ahora: datetime, p: dict) -> Jugador:
    """Si la cola está trabada por un herido, lo cura (en limpio si alcanza)."""
    while cola.estado_cabeza(j, ahora, p) == ("miembros", None):
        herido = next((s for s in j.secuaces if s.herido(ahora)), None)
        if herido is None:
            return j
        moneda = "limpio" if j.limpio >= precio_secuaz(j, p) else "sucio"
        try:
            j = curar_secuaz(j, herido.id, moneda, ahora, params=p)
        except AccionInvalida:
            return j
    return j


def _mejor_trabajo(j: Jugador, ahora: datetime, p: dict) -> str | None:
    """El de mayor nivel; a igual nivel, los contextuales (dan objetos y tienen espera)."""
    opciones = disponibles(j, ahora, params=p)
    if not opciones:
        return None
    catalogo = p["trabajos"]["catalogo"]
    return max(opciones, key=lambda n: (catalogo[n]["nivel"], catalogo[n]["contextual"]))


def _energia_al_volver(j: Jugador, horas: float, p: dict) -> float:
    """Energía que va a tener al volver, descontando lo que esperan los trabajos de la cola."""
    recargada = min(energia_maxima(j, p), j.energia + recarga_energia(j, p) * horas)
    return recargada - sum(cola.costo_energia(t.nombre, p) for t in cola.en_cola(j))


def _encolar(j: Jugador, ahora: datetime, rng: random.Random, perfil: Perfil, p: dict) -> Jugador:
    """Llena la cola sin gastar la energía que hace falta para la próxima mejora.

    Si al volver no le alcanzaría para la mejora, primero saca de la cola los
    últimos trabajos que todavía no arrancaron.
    """
    reserva = energia_reservada(j, perfil, p)
    horas = _horas_hasta_volver(perfil, ahora, p)
    while cola.en_cola(j) and _energia_al_volver(j, horas, p) < reserva:
        j = abortar(j, cola.en_cola(j)[-1].id, ahora, params=p)
    while len(cola.en_cola(j)) < p["trabajos"]["lugares_cola"]:
        nombre = _mejor_trabajo(j, ahora, p)
        if nombre is None:
            break
        if _energia_al_volver(j, horas, p) - cola.costo_energia(nombre, p) < reserva:
            break
        j = encolar(j, nombre, ahora, rng, params=p)
    return j


def sesion(j: Jugador, ahora: datetime, rng: random.Random, perfil: Perfil, p: dict,
           mejoras: list[datetime],
           pvp: Callable[[Jugador, datetime], Jugador] | None = None) -> Jugador:
    """Una entrada al juego: cobrar, imprevistos, médico, invertir, guardias, lavar,
    pelear (si hay un mundo con rivales) y encolar.

    Se pelea antes de encolar: la banda que sale a un trabajo no pelea.
    """
    j = cobrar(j, ahora, params=p)
    # De a uno: contestar uno puede gastar el objeto que pedía el siguiente.
    while visibles := imprevistos_visibles(j, ahora, params=p):
        v = visibles[0]
        opcion = "objeto" if "objeto" in v.opciones else perfil.imprevistos
        j = responder(j, v.trabajo_id, opcion, ahora, params=p)
    if perfil.estrategia != "inversion":
        j = _medico(j, ahora, p)
    j = _invertir(j, ahora, perfil, p, mejoras)
    j = _poner_guardias(j, ahora, perfil, p)
    j = _lavar(j, ahora, perfil, p)
    if perfil.estrategia == "inversion":
        return j
    if pvp is not None:
        j = pvp(j, ahora)
    return _encolar(j, ahora, rng, perfil, p)


# --- Temporada -----------------------------------------------------------


@dataclass
class Resultado:
    perfil: str
    dias: list[dict] = field(default_factory=list)  # foto al cierre de cada día
    mejoras: list[datetime] = field(default_factory=list)
    alcanzaba: list[datetime] = field(default_factory=list)  # cierres en que podía invertir
    final: Jugador | None = None
    agotado: bool = False  # terminó la temporada sin nada más en qué invertir

    def dia_nivel(self, nivel: int) -> int | None:
        return next((d["dia"] for d in self.dias if d["nivel"] >= nivel), None)

    @property
    def patrimonio(self) -> int:
        return self.dias[-1]["patrimonio"]

    def dia_agotado(self, inicio: datetime) -> float | None:
        """Día en que hizo la última inversión posible, si llegó a comprar todo."""
        if not self.agotado or not self.mejoras:
            return None
        return (max(self.mejoras) - inicio).total_seconds() / 86400

    def hueco_maximo(self, inicio: datetime, fin: datetime) -> float:
        """Días más largos sin poder mejorar nada mientras quedaba algo por comprar.

        Cuenta como «podía» cada inversión hecha y cada cierre del día en que
        algo ya alcanzaba (aunque el perfil no estuviera conectado para hacerlo).
        Si compró todo, el tramo final no cuenta: no estaba esperando, no había más.
        """
        marcas = [inicio] + sorted(self.mejoras + self.alcanzaba)
        if not self.agotado:
            marcas.append(fin)
        return max((b - a).total_seconds() / 86400 for a, b in zip(marcas, marcas[1:]))


def foto(j: Jugador, dia: int, p: dict) -> dict:
    return {
        "dia": dia,
        "patrimonio": patrimonio(j, params=p),
        "nivel": j.nivel,
        "respeto": j.respeto,
        "sucio": j.sucio,
        "limpio": j.limpio,
        "deposito": j.deposito.nivel,
        "punto_de_venta": j.punto_de_venta.nivel if j.punto_de_venta else 0,
        "lavadero": j.lavadero.nivel if j.lavadero else 0,
        "cuartel": j.cuartel,
        "secuaces": len(j.secuaces),
        "trabajos_ok": sum(j.maestria.values()),
        "equipo": sum(costo(a, p) * n for a, n in j.inventario.items() if se_vende(a, p)),
    }


def cierre_del_dia(dia: int, p: dict) -> datetime:
    return INICIO + (dia - 1) * DIA + timedelta(hours=p["temporada"]["horario_servidor"][1])


def simular(perfil: Perfil, *, dias: int | None = None, semilla: int = 0,
            params: dict | None = None) -> Resultado:
    p = params or cargar()
    dias = dias or p["temporada"]["dias"]
    rng = random.Random(semilla)
    abre = p["temporada"]["horario_servidor"][0]
    j = nuevo_jugador(INICIO + timedelta(hours=abre), id=perfil.nombre, es_ia=perfil.es_ia, params=p)
    res = Resultado(perfil.nombre)
    for dia in range(1, dias + 1):
        base = INICIO + (dia - 1) * DIA
        for hora in horas_del_dia(perfil, rng, p):
            ahora = base + timedelta(hours=hora)
            if ahora >= j.actualizado:
                j = sesion(j, ahora, rng, perfil, p, res.mejoras)
        j = cerrar_dia(j, dia, perfil, res, p)
    return terminar(j, res, p)


def cerrar_dia(j: Jugador, dia: int, perfil: Perfil, res: Resultado, p: dict) -> Jugador:
    """Avanza al cierre del servidor y saca la foto del día."""
    cierre = cierre_del_dia(dia, p)
    j = avanzar(j, cierre, params=p)
    if _alcanza_algo(cobrar(j, cierre, params=p), perfil, p):  # sin guardar: solo mira
        res.alcanzaba.append(cierre)
    res.dias.append(foto(j, dia, p))
    return j


def terminar(j: Jugador, res: Resultado, p: dict) -> Resultado:
    res.final = j
    res.agotado = not any(
        _costo(op, j, p) is not None for op in _opciones_inversion(j, "equilibrada", p)
    )
    return res


def con_cambios(params: dict, cambios: dict[str, object]) -> dict:
    """Copia de los parámetros con algunos valores cambiados («seccion.clave» → valor).

    Copia profunda: `cargar()` devuelve siempre el mismo diccionario y no hay
    que modificarlo.
    """
    p = copy.deepcopy(params)
    for ruta, valor in cambios.items():
        *secciones, clave = ruta.split(".")
        destino = p
        for s in secciones:
            destino = destino[s]
        if clave not in destino:
            raise KeyError(f"no existe el parámetro «{ruta}»")
        destino[clave] = valor
    return p


def con_cola(params: dict, lugares_cola: int) -> dict:
    return con_cambios(params, {"trabajos.lugares_cola": lugares_cola})
