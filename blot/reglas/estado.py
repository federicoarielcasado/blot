"""Estado del jugador y de sus negocios.

Son dataclasses congeladas: ningún estado se modifica. Las reglas devuelven uno
nuevo con `dataclasses.replace`, así la pureza la controla Python y no depende
de que nos acordemos.

El estado guarda cuándo se calculó por última vez (`actualizado`). La función
`economia.avanzar` lo lleva hasta un momento dado: por eso la producción sigue
corriendo aunque nadie mire.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from blot.reglas.parametros import cargar

TIPOS_NEGOCIO = ("deposito", "punto_de_venta", "lavadero")


class AccionInvalida(Exception):
    """La acción no se puede hacer (falta plata, energía, etc.). El motivo va en el mensaje."""


@dataclass(frozen=True)
class Negocio:
    """Un negocio de la cadena del puerto.

    stock: lo que espera ser procesado.
        depósito: cajas almacenadas · punto de venta: no se usa (toma del
        depósito) · lavadero: efectivo sucio cargado, todavía sin lavar.
    caja: lo producido y sin cobrar, en pesos.
        depósito: no se usa · punto de venta: sucio · lavadero: limpio.
    invertido: lo pagado entre apertura y mejoras (cuenta para el patrimonio).
    guardia_hasta: hasta cuándo está pago el guardia; None si no tiene.
    """

    nivel: int = 1
    stock: float = 0.0
    caja: float = 0.0
    invertido: int = 0
    guardia_hasta: datetime | None = None

    @property
    def tiene_guardia(self) -> bool:
        return self.guardia_hasta is not None


@dataclass(frozen=True)
class Jugador:
    """Todo lo que la economía necesita saber de un jugador."""

    actualizado: datetime
    sucio: int
    limpio: int
    energia: float
    salud: float
    nivel: int = 1
    respeto: int = 0
    cuartel: int = 1
    deposito: Negocio = field(default_factory=Negocio)
    punto_de_venta: Negocio | None = None
    lavadero: Negocio | None = None

    def negocio(self, tipo: str) -> Negocio | None:
        """El negocio de ese tipo, o None si no está abierto."""
        if tipo not in TIPOS_NEGOCIO:
            raise AccionInvalida(f"no existe el negocio «{tipo}»")
        return getattr(self, tipo)


def nuevo_jugador(ahora: datetime, *, params: dict | None = None) -> Jugador:
    """Un jugador recién llegado: kit inicial, barras llenas y solo el depósito."""
    p = params or cargar()
    return Jugador(
        actualizado=ahora,
        sucio=p["jugador"]["kit_efectivo_sucio"],
        limpio=0,
        energia=float(p["energia"]["maximo_inicial"]),
        salud=float(p["salud"]["maximo"]),
    )
