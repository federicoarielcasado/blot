"""Lo que pasa en el servidor, para el panel de control.

Todo vive en memoria y se pierde al reiniciar: son métricas de operación
(cuántos pedidos, cuánto tardan, qué falló, quién está conectado), no datos
del juego. Lo que importa para el juego está en la base.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

MUESTRAS = 500     # tiempos de respuesta que se guardan por ruta
EVENTOS = 500
ERRORES = 50


@dataclass
class Ruta:
    pedidos: int = 0
    rechazos: int = 0   # 4xx: la regla no lo permitió o el pedido estaba mal
    errores: int = 0    # 5xx sin contar el horario y el mantenimiento: un error nuestro
    tiempos: deque = field(default_factory=lambda: deque(maxlen=MUESTRAS))  # ms

    def resumen(self) -> dict:
        ts = sorted(self.tiempos)

        def pct(q: float) -> float | None:
            return round(ts[min(len(ts) - 1, int(q * len(ts)))], 1) if ts else None

        return {"pedidos": self.pedidos, "rechazos": self.rechazos, "errores": self.errores,
                "p50_ms": pct(0.50), "p95_ms": pct(0.95), "max_ms": round(ts[-1], 1) if ts else None}


class Monitor:
    def __init__(self, ahora: datetime):
        self.inicio = ahora
        self._lock = threading.Lock()  # la IA corre en otro hilo
        self.rutas: dict[str, Ruta] = {}
        self.momentos: deque[datetime] = deque(maxlen=20_000)  # para pedidos por minuto
        self.vistos: dict[str, datetime] = {}  # jugador → último pedido
        self.plataformas: dict[str, dict] = {}  # jugador → desde dónde hizo el último pedido
        self.eventos: deque[dict] = deque(maxlen=EVENTOS)
        self.errores: deque[dict] = deque(maxlen=ERRORES)
        self.numero = 0  # de evento, para pedir «desde»
        self.persistir = None  # función que guarda el evento en la base

    def pedido(self, ruta: str, estado: int, ms: float, ahora: datetime,
               jugador: str | None = None, plataforma: dict | None = None) -> None:
        with self._lock:
            r = self.rutas.setdefault(ruta, Ruta())
            r.pedidos += 1
            r.tiempos.append(ms)
            if 400 <= estado < 500:
                r.rechazos += 1
            elif estado >= 500 and estado != 503:  # 503: cerrado por horario o mantenimiento
                r.errores += 1
            self.momentos.append(ahora)
            if jugador:
                self.vistos[jugador] = ahora
                if plataforma:
                    self.plataformas[jugador] = plataforma

    def evento(self, ahora: datetime, tipo: str, texto: str, *, jugador: str | None = None,
               rival: str | None = None, datos: dict | None = None) -> None:
        """Lo anota en memoria (para el panel en vivo) y, si hay base, también ahí."""
        with self._lock:
            self.numero += 1
            self.eventos.append({"n": self.numero, "cuando": ahora.isoformat(), "tipo": tipo,
                                 "texto": texto, "jugador": jugador, "rival": rival})
        if self.persistir is not None:
            self.persistir(ahora, tipo, texto, jugador, rival, datos)

    def error(self, ahora: datetime, donde: str, detalle: str) -> None:
        with self._lock:
            self.errores.append({"cuando": ahora.isoformat(), "donde": donde, "detalle": detalle})
        self.evento(ahora, "error", f"error en {donde}")

    # --- Lecturas ------------------------------------------------------

    def activos(self, ahora: datetime, minutos: int = 15) -> list[str]:
        with self._lock:
            return sorted(j for j, t in self.vistos.items() if ahora - t <= timedelta(minutes=minutos))

    def por_minuto(self, ahora: datetime, minutos: int = 5) -> float:
        with self._lock:
            desde = ahora - timedelta(minutes=minutos)
            return round(sum(1 for t in self.momentos if t >= desde) / minutos, 1)

    def metricas(self, ahora: datetime) -> dict:
        with self._lock:
            rutas = {k: r.resumen() for k, r in sorted(self.rutas.items())}
            total = sum(r.pedidos for r in self.rutas.values())
            errores = sum(r.errores for r in self.rutas.values())
        return {
            "desde": self.inicio.isoformat(),
            "segundos_encendido": int((ahora - self.inicio).total_seconds()),
            "pedidos": total,
            "errores": errores,
            "pedidos_por_minuto": self.por_minuto(ahora),
            "rutas": rutas,
        }

    def eventos_desde(self, n: int = 0) -> list[dict]:
        with self._lock:
            return [e for e in self.eventos if e["n"] > n]
