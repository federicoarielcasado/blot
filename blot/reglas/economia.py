"""Economía del MVP: producción, venta, cobro, lavado, mejoras y guardias.

Todas las acciones empiezan llamando a `avanzar`, que lleva el estado hasta
`ahora`, y recién después aplican lo suyo. Así una mejora nunca cambia la
producción de las horas que ya pasaron.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import datetime, timedelta

from blot.reglas.estado import TIPOS_NEGOCIO, AccionInvalida, Jugador, Negocio
from blot.reglas.parametros import cargar

HORAS_DIA = 24  # conversión de unidades, no un parámetro de juego
DIA = timedelta(days=1)

_EPS = 1e-9  # tolerancia para comparar floats contra los topes
_EPS_PESOS = 1e-6  # para que 2879.9999999 cuente como 2880 al cobrar
_MAX_TRAMOS = 20  # la cadena cambia de régimen pocas veces; más es un error


# --- Tasas ---------------------------------------------------------------


def produccion_deposito(nivel: int, params: dict) -> float:
    """Cajas por hora que produce el depósito."""
    return float(params["negocios"]["deposito"]["produccion"][nivel - 1])


def ventas_punto(nivel: int, params: dict) -> float:
    """Cajas por hora que vende el punto de venta."""
    return float(params["negocios"]["punto_de_venta"]["produccion"][nivel - 1])


def capacidad_lavadero(nivel: int, params: dict) -> float:
    """Pesos sucios que el lavadero procesa por día."""
    return float(params["negocios"]["lavadero"]["capacidad"][nivel - 1])


def energia_maxima(j: Jugador, params: dict) -> float:
    """Máximo de energía. Por ahora fijo; el crecimiento por nivel llega con trabajos y energía."""
    return float(params["energia"]["maximo_inicial"])


def nivel_maximo_negocio(params: dict) -> int:
    return len(params["mejoras"]) + 1


def carga_disponible(j: Jugador, *, params: dict | None = None) -> int:
    """Cuánto sucio más acepta el lavadero ahora (0 si no hay lavadero)."""
    p = params or cargar()
    lav = j.lavadero
    if lav is None:
        return 0
    tope = capacidad_lavadero(lav.nivel, p) * p["economia"]["horas_carga_lavadero"] / HORAS_DIA
    return max(0, math.floor(tope - lav.stock + _EPS_PESOS))


# --- Avanzar el tiempo ---------------------------------------------------


def avanzar(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Lleva el estado hasta `ahora`: guardias, barras, cadena y lavadero.

    Avanzar de una vez o en varios pasos da el mismo resultado: entrar más
    seguido no produce más.
    """
    p = params or cargar()
    if ahora < j.actualizado:
        raise ValueError("no se puede avanzar hacia atrás en el tiempo")
    horas = (ahora - j.actualizado).total_seconds() / 3600
    # La producción no toca el sucio en mano, así que los sueldos se pueden
    # resolver aparte, sin intercalarlos con la cadena.
    j = _pagar_guardias(j, ahora, p)
    j = _recargar_barras(j, horas, p)
    j = _producir_cadena(j, horas, p)
    j = _procesar_lavadero(j, horas, p)
    return replace(j, actualizado=ahora)


def _recargar(valor: float, maximo: float, horas_llenado: float, horas: float) -> float:
    if valor >= maximo:  # si algo lo dejó por encima del máximo, no se recorta
        return valor
    return min(maximo, valor + maximo / horas_llenado * horas)


def _recargar_barras(j: Jugador, horas: float, p: dict) -> Jugador:
    energia = _recargar(j.energia, energia_maxima(j, p), p["energia"]["horas_llenado"], horas)
    salud = _recargar(j.salud, float(p["salud"]["maximo"]), p["salud"]["horas_llenado"], horas)
    return replace(j, energia=energia, salud=salud)


def _producir_cadena(j: Jugador, horas: float, p: dict) -> Jugador:
    """Depósito → punto de venta, resuelto por tramos.

    Entre dos acciones las tasas son constantes, así que el estado cambia en
    línea recta hasta que pasa un evento: el depósito se vacía, el depósito se
    llena o la caja del punto de venta llega a su tope. Se calcula cuándo pasa
    el próximo, se salta hasta ahí y se repite. Es exacto y no depende del
    tamaño del paso.
    """
    dep = j.deposito
    tope_h = p["economia"]["horas_tope_almacen"]
    prod = produccion_deposito(dep.nivel, p)
    d_max = prod * tope_h

    pv = j.punto_de_venta
    if pv is None:
        stock = max(dep.stock, min(d_max, dep.stock + prod * horas))
        return replace(j, deposito=replace(dep, stock=stock))

    precio = p["economia"]["precio_caja"]
    venta = ventas_punto(pv.nivel, p)
    c_max = venta * tope_h * precio
    d, c = dep.stock, pv.caja
    restante = horas

    for _ in range(_MAX_TRAMOS):
        if restante <= _EPS:
            break
        # Cajas por hora que vende el punto de venta en este tramo.
        if c >= c_max - _EPS:
            s = 0.0
        elif d > _EPS:
            s = venta
        else:
            s = min(venta, prod)  # sin stock, vende lo que va saliendo del depósito
        # Cambio por hora del stock del depósito; lleno, deja de producir.
        neto = prod - s
        if d >= d_max - _EPS:
            neto = min(0.0, neto)

        dt = restante
        if neto < 0:
            dt = min(dt, d / -neto)
        elif neto > 0:
            dt = min(dt, (d_max - d) / neto)
        if s > 0:
            dt = min(dt, (c_max - c) / (s * precio))

        d = d + neto * dt
        c = c + s * precio * dt
        # Pegar a los bordes para que el próximo tramo vea el evento.
        if d < _EPS:
            d = 0.0
        if d > d_max - _EPS:
            d = d_max
        if c > c_max - _EPS:
            c = c_max
        restante -= dt
    else:
        raise RuntimeError("la cadena no convergió: revisar _producir_cadena")

    return replace(j, deposito=replace(dep, stock=d), punto_de_venta=replace(pv, caja=c))


def _procesar_lavadero(j: Jugador, horas: float, p: dict) -> Jugador:
    lav = j.lavadero
    if lav is None or lav.stock <= 0:
        return j
    tasa = capacidad_lavadero(lav.nivel, p) / HORAS_DIA
    lavado = min(lav.stock, tasa * horas)
    limpio = lavado * (1 - p["economia"]["comision_lavado"])
    return replace(j, lavadero=replace(lav, stock=lav.stock - lavado, caja=lav.caja + limpio))


def _pagar_guardias(j: Jugador, ahora: datetime, p: dict) -> Jugador:
    """Cobra los sueldos vencidos en orden cronológico; sin plata, el guardia se va.

    El sueldo se paga por día adelantado y no de a poco, porque el efectivo es
    entero: descontar $8,33 por hora obligaría a guardar centavos sueltos.
    """
    costo = p["guardia"]["costo_diario"]
    negocios = {t: j.negocio(t) for t in TIPOS_NEGOCIO}
    sucio = j.sucio
    while True:
        vencidos = [
            (n.guardia_hasta, t)
            for t, n in negocios.items()
            if n is not None and n.guardia_hasta is not None and n.guardia_hasta <= ahora
        ]
        if not vencidos:
            break
        hasta, t = min(vencidos)
        if sucio >= costo:
            sucio -= costo
            negocios[t] = replace(negocios[t], guardia_hasta=hasta + DIA)
        else:
            negocios[t] = replace(negocios[t], guardia_hasta=None)
    return replace(j, sucio=sucio, **negocios)


# --- Acciones ------------------------------------------------------------


def cobrar(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Cobra la caja del punto de venta (sucio) y la del lavadero (limpio).

    Se cobran pesos enteros; la fracción queda en la caja para la próxima.
    """
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    cambios: dict = {}
    if j.punto_de_venta is not None:
        pesos = math.floor(j.punto_de_venta.caja + _EPS_PESOS)
        cambios["sucio"] = j.sucio + pesos
        cambios["punto_de_venta"] = replace(
            j.punto_de_venta, caja=max(0.0, j.punto_de_venta.caja - pesos)
        )
    if j.lavadero is not None:
        pesos = math.floor(j.lavadero.caja + _EPS_PESOS)
        cambios["limpio"] = j.limpio + pesos
        cambios["lavadero"] = replace(j.lavadero, caja=max(0.0, j.lavadero.caja - pesos))
    return replace(j, **cambios)


def lavar(j: Jugador, monto: int, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Carga efectivo sucio en el lavadero, que lo lava de a poco (ver `avanzar`)."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if j.lavadero is None:
        raise AccionInvalida("no tenés lavadero")
    if monto <= 0:
        raise AccionInvalida("el monto a lavar tiene que ser positivo")
    if monto > j.sucio:
        raise AccionInvalida(f"no tenés ${monto} sucios")
    disponible = carga_disponible(j, params=p)
    if monto > disponible:
        raise AccionInvalida(f"el lavadero acepta hasta ${disponible} más")
    lav = replace(j.lavadero, stock=j.lavadero.stock + monto)
    return replace(j, sucio=j.sucio - monto, lavadero=lav)


def _pagar(j: Jugador, dinero: int, moneda: str, energia: float) -> Jugador:
    """Descuenta un costo o levanta AccionInvalida si no alcanza."""
    if moneda not in ("sucio", "limpio"):
        raise ValueError(f"moneda desconocida: {moneda}")
    if getattr(j, moneda) < dinero:
        raise AccionInvalida(f"hacen falta ${dinero} {moneda}s")
    if j.energia < energia:
        raise AccionInvalida(f"hacen falta {energia} de energía")
    return replace(j, **{moneda: getattr(j, moneda) - dinero}, energia=j.energia - energia)


def abrir(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Abre un negocio en nivel 1. El depósito viene incluido."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    if j.negocio(tipo) is not None:
        raise AccionInvalida(f"ya tenés {tipo}")
    datos = p["negocios"][tipo]
    costo = datos["costo_apertura"]
    j = _pagar(j, costo, datos["moneda_apertura"], 0)
    return replace(j, **{tipo: Negocio(nivel=1, invertido=costo)})


def mejorar(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Sube un negocio un nivel, pagando dinero y energía."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    n = j.negocio(tipo)
    if n is None:
        raise AccionInvalida(f"no tenés {tipo}")
    if n.nivel >= nivel_maximo_negocio(p):
        raise AccionInvalida(f"{tipo} ya está en el nivel máximo")
    mejora = next(m for m in p["mejoras"] if m["nivel"] == n.nivel + 1)
    j = _pagar(j, mejora["dinero"], mejora["moneda"], mejora["energia"])
    n = replace(n, nivel=n.nivel + 1, invertido=n.invertido + mejora["dinero"])
    return replace(j, **{tipo: n})


def mejorar_cuartel(j: Jugador, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Sube el cuartel un nivel (más lugares para secuaces)."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    c = p["cuartel"]
    if j.cuartel >= c["niveles"]:
        raise AccionInvalida("el cuartel ya está en el nivel máximo")
    i = j.cuartel - 1
    j = _pagar(j, c["costo_mejora"][i], c["moneda_mejora"], c["energia_mejora"][i])
    return replace(j, cuartel=j.cuartel + 1)


def poner_guardia(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Contrata un guardia para el negocio; paga el primer día en el momento."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    n = j.negocio(tipo)
    if n is None:
        raise AccionInvalida(f"no tenés {tipo}")
    if n.tiene_guardia:
        raise AccionInvalida(f"{tipo} ya tiene guardia")
    j = _pagar(j, p["guardia"]["costo_diario"], "sucio", 0)
    return replace(j, **{tipo: replace(n, guardia_hasta=ahora + DIA)})


def sacar_guardia(j: Jugador, tipo: str, ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Despide al guardia. Lo ya pagado no se devuelve."""
    p = params or cargar()
    j = avanzar(j, ahora, params=p)
    n = j.negocio(tipo)
    if n is None or not n.tiene_guardia:
        raise AccionInvalida(f"{tipo} no tiene guardia")
    return replace(j, **{tipo: replace(n, guardia_hasta=None)})


# --- Ranking -------------------------------------------------------------


def patrimonio(j: Jugador, *, params: dict | None = None) -> int:
    """Limpio + invertido en negocios + la mitad del sucio (porque está en riesgo).

    Lo cargado en el lavadero sigue siendo sucio y lo lavado sin retirar ya es
    limpio: así cargar el lavadero no baja el patrimonio. La caja del punto de
    venta sin cobrar no cuenta: premia cobrar.
    """
    p = params or cargar()
    peso = p["ranking"]["peso_sucio_patrimonio"]
    negocios = [n for t in TIPOS_NEGOCIO if (n := j.negocio(t)) is not None]
    invertido = sum(n.invertido for n in negocios)
    limpio = j.limpio
    sucio = float(j.sucio)
    if j.lavadero is not None:
        limpio += j.lavadero.caja
        sucio += j.lavadero.stock
    return math.floor(limpio + invertido + peso * sucio + _EPS_PESOS)
