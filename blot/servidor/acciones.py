"""Las acciones que un jugador puede pedir, y lo que ve de sí mismo.

Cada acción es una función chica que traduce los argumentos del pedido a la
regla correspondiente. La lista es cerrada: el servidor no ejecuta nada que
no esté acá. Los argumentos se validan contra la firma antes de llamar, así
un pedido mal armado no se confunde con un error de las reglas.
"""

from __future__ import annotations

import inspect
import math
import random
from datetime import datetime

from blot.reglas import banda, bienvenida, catalogo, cola, combate, economia, mercado, produccion, trabajos
from blot.reglas.combate import programar_defensa
from blot.reglas.estado import AccionInvalida, Jugador, ReglaDefensa
from blot.reglas.progresion import energia_maxima, respeto_acumulado
from blot.reglas.tiempo import avanzar
from blot.servidor.serializacion import a_json


def _cobrar(j, ahora, rng, p):
    return economia.cobrar(j, ahora, params=p)


def _lavar(j, ahora, rng, p, *, monto: int):
    return economia.lavar(j, int(monto), ahora, params=p)


def _abrir(j, ahora, rng, p, *, tipo: str):
    return economia.abrir(j, tipo, ahora, params=p)


def _mejorar(j, ahora, rng, p, *, tipo: str):
    return economia.mejorar(j, tipo, ahora, params=p)


def _mejorar_cuartel(j, ahora, rng, p):
    return economia.mejorar_cuartel(j, ahora, params=p)


def _poner_guardia(j, ahora, rng, p, *, tipo: str):
    return economia.poner_guardia(j, tipo, ahora, params=p)


def _sacar_guardia(j, ahora, rng, p, *, tipo: str):
    return economia.sacar_guardia(j, tipo, ahora, params=p)


def _comprar(j, ahora, rng, p, *, articulo: str, cantidad: int = 1):
    return mercado.comprar(j, articulo, ahora, cantidad=int(cantidad), params=p)


def _vender(j, ahora, rng, p, *, articulo: str, cantidad: int = 1):
    return mercado.vender(j, articulo, ahora, cantidad=int(cantidad), params=p)


def _mejorar_arma(j, ahora, rng, p, *, arma: str):
    return mercado.mejorar_arma(j, arma, ahora, params=p)


def _curar(j, ahora, rng, p, *, moneda: str):
    return mercado.curar(j, moneda, ahora, params=p)


def _curar_secuaz(j, ahora, rng, p, *, secuaz: int, moneda: str):
    return mercado.curar_secuaz(j, int(secuaz), moneda, ahora, params=p)


def _encolar(j, ahora, rng, p, *, trabajo: str):
    return trabajos.encolar(j, trabajo, ahora, rng, params=p)


def _abortar(j, ahora, rng, p, *, trabajo_id: int):
    return trabajos.abortar(j, int(trabajo_id), ahora, params=p)


def _responder(j, ahora, rng, p, *, trabajo_id: int, opcion: str):
    return trabajos.responder(j, int(trabajo_id), opcion, ahora, params=p)


def _reserva_energia(j, ahora, rng, p, *, reserva: float):
    return trabajos.fijar_reserva_energia(j, float(reserva), ahora, params=p)


def _contratar(j, ahora, rng, p, *, candidato: int):
    return banda.contratar_secuaz(j, ahora, candidato=int(candidato), params=p)


def _equipar(j, ahora, rng, p, *, miembro: int, arma: str | None):
    return banda.equipar(j, int(miembro), arma, ahora, params=p)


def _armar_guardia(j, ahora, rng, p, *, tipo: str, arma: str | None):
    return banda.armar_guardia(j, tipo, arma, ahora, params=p)


def _defensa(j, ahora, rng, p, *, reglas: list):
    try:
        reglas = [ReglaDefensa(r["condicion"], r["accion"]) for r in reglas]
    except (TypeError, KeyError) as e:
        raise AccionInvalida("cada regla lleva «condicion» y «accion»") from e
    return programar_defensa(avanzar(j, ahora, params=p), reglas, params=p)


# --- Bienvenida guiada ------------------------------------------------------


def _bienvenida_seguir(j, ahora, rng, p):
    return bienvenida.siguiente(avanzar(j, ahora, params=p), params=p)


def _bienvenida_saltar(j, ahora, rng, p):
    return bienvenida.saltar(avanzar(j, ahora, params=p))


def _primer_trabajo(j, ahora, rng, p):
    return bienvenida.primer_trabajo(j, ahora, rng, params=p)


def _practica_empezar(j, ahora, rng, p):
    return bienvenida.empezar_practica(j, ahora, params=p)


def _practica_ronda(j, ahora, rng, p, *, accion: str, objeto: str | None = None):
    return bienvenida.ronda_practica(avanzar(j, ahora, params=p), accion, rng, objeto=objeto, params=p)


def _defensa_propuesta(j, ahora, rng, p):
    return programar_defensa(avanzar(j, ahora, params=p), [bienvenida.regla_propuesta(p)], params=p)


ACCIONES = {
    "cobrar": _cobrar,
    "lavar": _lavar,
    "abrir": _abrir,
    "mejorar": _mejorar,
    "mejorar_cuartel": _mejorar_cuartel,
    "poner_guardia": _poner_guardia,
    "sacar_guardia": _sacar_guardia,
    "comprar": _comprar,
    "vender": _vender,
    "mejorar_arma": _mejorar_arma,
    "curar": _curar,
    "curar_secuaz": _curar_secuaz,
    "encolar": _encolar,
    "abortar": _abortar,
    "responder": _responder,
    "reserva_energia": _reserva_energia,
    "contratar": _contratar,
    "equipar": _equipar,
    "armar_guardia": _armar_guardia,
    "defensa": _defensa,
    "bienvenida_seguir": _bienvenida_seguir,
    "bienvenida_saltar": _bienvenida_saltar,
    "primer_trabajo": _primer_trabajo,
    "practica_empezar": _practica_empezar,
    "practica_ronda": _practica_ronda,
    "defensa_propuesta": _defensa_propuesta,
}


class AccionDesconocida(Exception):
    pass


class ArgumentosInvalidos(Exception):
    pass


def ejecutar(j: Jugador, accion: str, args: dict, ahora: datetime, rng: random.Random,
             p: dict) -> Jugador:
    """Corre una acción de la lista. Falla con AccionInvalida si las reglas no la permiten."""
    fn = ACCIONES.get(accion)
    if fn is None:
        raise AccionDesconocida(accion)
    try:
        inspect.signature(fn).bind(j, ahora, rng, p, **args)
    except TypeError as e:
        raise ArgumentosInvalidos(str(e)) from e
    return fn(j, ahora, rng, p, **args)


def _negocios(j: Jugador, p: dict) -> dict:
    """Ritmo de cada negocio y cuánto de lo guardado un golpe podría llevarse."""
    ritmo = {"deposito": produccion.produccion_deposito, "punto_de_venta": produccion.ventas_punto,
             "lavadero": lambda n, p: produccion.capacidad_lavadero(n, p) / produccion.HORAS_DIA}
    info = {}
    for tipo, f in ritmo.items():
        n = getattr(j, tipo)
        if n is None:
            continue
        info[tipo] = {"por_hora": round(f(n.nivel, p), 2),
                      "por_hora_siguiente": round(f(n.nivel + 1, p), 2) if n.nivel < economia.nivel_maximo_negocio(p) else None,
                      "bajo_llave": math.floor(combate.bajo_llave(tipo, n, p)),
                      "expuesto": math.floor(combate.expuesto(tipo, n, p))}
    return info


def _bienvenida(j: Jugador, p: dict) -> dict | None:
    """En qué paso está y qué le falta; None si ya la terminó."""
    if j.bienvenida is None:
        return None
    lista = bienvenida.pasos(p)
    return {"paso": j.bienvenida, "numero": lista.index(j.bienvenida) + 1, "total": len(lista),
            "falta": bienvenida.pendiente(j, j.bienvenida, p)}


def _inventario(j: Jugador, p: dict) -> dict:
    """Por artículo: cuántos están libres, cuánto paga el Mercado y a qué se mejora."""
    info = {}
    for articulo, cantidad in j.inventario.items():
        if cantidad <= 0:
            continue
        mejora = mercado.mejora_de_arma(articulo, p)
        vende = catalogo.se_vende(articulo, p)
        info[articulo] = {
            "libres": cantidad - banda.armas_en_uso(j, articulo),
            "reventa": catalogo.reventa(articulo, p) if vende else None,
            "moneda_venta": mercado.moneda_venta(articulo, p) if vende else None,
            "mejora": mejora,
            "precio_mejora": p["armas"]["catalogo"][mejora]["precio"] if mejora else None,
        }
    return info


def vista(j: Jugador, ahora: datetime, p: dict) -> dict:
    """Lo que el jugador ve de sí mismo: su estado y algunos datos calculados.

    Nunca los dados de los trabajos: con ellos se sabría de antemano cómo
    sale cada imprevisto.
    """
    j = avanzar(j, ahora, params=p)
    estado = a_json(j)
    for t, tr in zip(estado["trabajos"], j.trabajos):
        del t["dados"]
        t["fin"] = tr.fin.isoformat() if tr.inicio else None  # para la barra de progreso
    return {
        "jugador": estado,
        "patrimonio": economia.patrimonio(j, params=p),
        "energia_maxima": energia_maxima(j, p),
        "salud_maxima": p["salud"]["maximo"],
        "respeto_nivel": respeto_acumulado(j.nivel, p),        # el respeto con que se llegó al nivel
        "respeto_siguiente": respeto_acumulado(j.nivel + 1, p),
        "lugares_cola": cola.lugares_cola(j, p),
        "lugares_secuaces": banda.lugares(j, p),
        "trabajos_disponibles": trabajos.disponibles(j, ahora, params=p),
        "trabajos_info": trabajos.fichas(j, ahora, params=p),
        "negocios_info": _negocios(j, p),
        "inventario_info": _inventario(j, p),
        "bienvenida": _bienvenida(j, p),
        "medico": {"salud": mercado.precio_salud(j, max(0.0, p["salud"]["maximo"] - j.salud), p),
                   "secuaz": mercado.precio_secuaz(j, p)},
        "carga_lavadero": economia.carga_disponible(j, params=p) if j.lavadero else 0,
        "imprevistos": a_json(trabajos.imprevistos_visibles(j, ahora, params=p)),
    }
