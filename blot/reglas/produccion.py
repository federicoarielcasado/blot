"""Lo que corre de forma continua entre eventos: barras, cadena y lavadero.

Más el pago de los guardias, que es un evento diario. Nada de esto llama a
`avanzar`: lo usa `tiempo.avanzar` entre evento y evento.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

from blot.reglas.estado import TIPOS_NEGOCIO, Jugador
from blot.reglas.progresion import energia_maxima

HORAS_DIA = 24  # conversión de unidades, no un parámetro de juego
DIA = timedelta(days=1)

_EPS = 1e-9  # tolerancia para comparar floats contra los topes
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


# --- Continuo ------------------------------------------------------------


def multiplicador_ingresos(j: Jugador, p: dict) -> float:
    """La IA gana menos por venta y por trabajo, para dejarles margen a los jugadores."""
    return p["ia"]["multiplicador_ingresos"] if j.es_ia else 1.0


def continuo(j: Jugador, hasta: datetime, params: dict) -> Jugador:
    """Lleva barras, cadena y lavadero hasta `hasta`, sin eventos en el medio.

    Cortar el intervalo en pedazos da el mismo resultado: todas las partes son
    exactas para cualquier corte.
    """
    horas = (hasta - j.actualizado).total_seconds() / 3600
    if horas <= 0:
        return j
    j = _recargar_barras(j, horas, params)
    j = _producir_cadena(j, horas, params)
    j = _procesar_lavadero(j, horas, params)
    return replace(j, actualizado=hasta)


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

    Entre dos eventos las tasas son constantes, así que el estado cambia en
    línea recta hasta que pasa algo: el depósito se vacía, el depósito se llena
    o la caja del punto de venta llega a su tope. Se calcula cuándo pasa lo
    próximo, se salta hasta ahí y se repite. Es exacto y no depende del tamaño
    del paso.
    """
    dep = j.deposito
    tope_h = p["economia"]["horas_tope_almacen"]
    prod = produccion_deposito(dep.nivel, p)
    d_max = prod * tope_h

    pv = j.punto_de_venta
    if pv is None:
        stock = max(dep.stock, min(d_max, dep.stock + prod * horas))
        return replace(j, deposito=replace(dep, stock=stock))

    precio = p["economia"]["precio_caja"] * multiplicador_ingresos(j, p)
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


# --- Guardias ------------------------------------------------------------


def proximo_pago_guardia(j: Jugador) -> datetime | None:
    vencimientos = [
        n.guardia_hasta
        for t in TIPOS_NEGOCIO
        if (n := j.negocio(t)) is not None and n.guardia_hasta is not None
    ]
    return min(vencimientos, default=None)


def pagar_guardias(j: Jugador, ahora: datetime, p: dict) -> Jugador:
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
