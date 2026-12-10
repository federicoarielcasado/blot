"""Estado del jugador, sus negocios, su banda y sus trabajos.

Son dataclasses congeladas: ningún estado se modifica. Las reglas devuelven uno
nuevo con `dataclasses.replace`, así la pureza la controla Python y no depende
de que nos acordemos. Los diccionarios (maestría, inventario...) no se pueden
congelar: la convención es no modificarlos nunca y armar uno nuevo.

El estado guarda cuándo se calculó por última vez (`actualizado`). La función
`tiempo.avanzar` lo lleva hasta un momento dado: por eso la producción y los
trabajos siguen corriendo aunque nadie mire.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from blot.reglas.parametros import cargar

TIPOS_NEGOCIO = ("deposito", "punto_de_venta", "lavadero")
JEFE = 0  # id del jefe entre los miembros de un trabajo; los secuaces van de 1 en adelante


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
    guardia_arma: el arma que lleva el guardia (sale del inventario).
    guardia_herido_hasta: si un golpe le salió bien al atacante, el guardia
        queda herido y el negocio está sin defensa hasta esa hora.
    """

    nivel: int = 1
    stock: float = 0.0
    caja: float = 0.0
    invertido: int = 0
    guardia_hasta: datetime | None = None
    guardia_arma: str | None = None
    guardia_herido_hasta: datetime | None = None

    @property
    def tiene_guardia(self) -> bool:
        return self.guardia_hasta is not None

    def defendido(self, t: datetime) -> bool:
        """Si hay un guardia sano: sin él, el golpe sale bien solo."""
        herido = self.guardia_herido_hasta is not None and self.guardia_herido_hasta > t
        return self.tiene_guardia and not herido


@dataclass(frozen=True)
class Emblema:
    """Marco, color y estilo, más un símbolo o unas iniciales (uno de los dos)."""

    marco: str
    color: str
    estilo: str
    simbolo: str | None = None
    iniciales: str | None = None


@dataclass(frozen=True)
class RondaPractica:
    numero: int
    accion: str  # «atacar» o «escapar»
    objeto: str | None
    gano: bool | None  # None si fue un escape logrado


@dataclass(frozen=True)
class Practica:
    """La pelea de la bienvenida contra el rival de práctica: no gasta nada ni cuenta para nada."""

    poder_propio: float
    poder_rival: float
    salud_propia: float
    salud_rival: float
    objetos: dict[str, int] = field(default_factory=dict)  # los que tiene para usar
    usados: dict[str, int] = field(default_factory=dict)
    rondas: tuple[RondaPractica, ...] = ()
    final: str | None = None


@dataclass(frozen=True)
class Candidato:
    """Un secuaz que se ofrece hoy: nombre, apellido y retrato coinciden en género."""

    nombre: str
    apellido: str
    retrato: str


@dataclass(frozen=True)
class Secuaz:
    id: int
    herido_hasta: datetime | None = None
    nombre: str = ""
    retrato: str = ""

    def herido(self, t: datetime) -> bool:
        return self.herido_hasta is not None and self.herido_hasta > t


@dataclass(frozen=True)
class ImprevistoPlan:
    """Un imprevisto sorteado al encolar: cuál es, cuándo aparece y sus dados."""

    tipo: str
    momento: float  # fracción de la duración en que aparece
    dado_riesgo: float  # se compara con la chance de la opción arriesgada
    dado_herido: float  # elige qué miembro vuelve herido


@dataclass(frozen=True)
class Dados:
    """Todo el azar de un trabajo, tirado al encolar.

    Son números entre 0 y 1 que se comparan recién cuando hacen falta. Así
    `avanzar` no usa azar, el resultado no depende de cuándo entra el jugador y
    la maestría ganada mientras el trabajo esperaba en la cola se aplica igual.
    """

    duracion: float
    exito: float
    botin: float
    objetos: tuple[float, ...]  # uno por fila de la tabla de botín de objetos
    imprevistos: tuple[ImprevistoPlan, ...]


@dataclass(frozen=True)
class Resolucion:
    tipo: str
    opcion: str  # "arriesgada", "segura" u "objeto"
    salio_bien: bool
    cuando: datetime


@dataclass(frozen=True)
class Trabajo:
    """Un trabajo en la cola (inicio None) o en curso."""

    id: int
    nombre: str
    dados: Dados
    inicio: datetime | None = None
    duracion_base: float = 0.0  # horas, fijada al arrancar
    miembros: tuple[int, ...] = ()
    extra_tiempo: float = 0.0  # suma de los efectos de los imprevistos
    extra_botin: float = 0.0
    heridos: tuple[int, ...] = ()
    resueltos: tuple[Resolucion, ...] = ()
    acelerado: bool = False  # el primer trabajo de la bienvenida dura un minuto

    @property
    def fin(self) -> datetime:
        assert self.inicio is not None, "el trabajo todavía no arrancó"
        return self.inicio + timedelta(hours=self.duracion_base * (1 + self.extra_tiempo))


@dataclass(frozen=True)
class ReglaDefensa:
    """«Si pasa X → hago Y». Ver `combate.CONDICIONES` y `combate.ACCIONES`."""

    condicion: str
    accion: str


@dataclass(frozen=True)
class RegistroPelea:
    """Una pelea en las últimas 24 h: alimenta ataques repetidos, venganza y topes."""

    rival: str
    cuando: datetime
    rol: str  # "ataque" o "defensa"
    tipo: str  # "ataque" o "golpe"
    resultado: str  # "gano", "perdio", "escape" o "humo"
    plata: int  # lo que ganó (positivo) o perdió (negativo) en esa pelea


@dataclass(frozen=True)
class Jugador:
    """Todo lo que las reglas necesitan saber de un jugador."""

    actualizado: datetime
    sucio: int
    limpio: int
    energia: float
    salud: float
    nivel: int = 1
    respeto: int = 0  # acumulado en la temporada
    cuartel: int = 1
    deposito: Negocio = field(default_factory=Negocio)
    punto_de_venta: Negocio | None = None
    lavadero: Negocio | None = None
    secuaces: tuple[Secuaz, ...] = ()
    trabajos: tuple[Trabajo, ...] = ()  # en curso y en la cola, en orden de llegada
    proximo_id: int = 1
    maestria: dict[str, int] = field(default_factory=dict)  # veces completado por trabajo
    esperas: dict[str, datetime] = field(default_factory=dict)  # contextuales: disponibles desde
    inventario: dict[str, int] = field(default_factory=dict)
    libreta: frozenset[str] = frozenset()  # imprevistos cuyo objeto ya descubrió
    reserva_energia: float = 0.0  # la cola no arranca trabajos que la dejen por debajo de esto
    id: str = ""
    es_ia: bool = False
    creado: datetime | None = None
    protegido: bool = True  # protección de novato; se pierde antes si ataca a un jugador
    poderio: float = 0.0
    equipo: dict[int, str] = field(default_factory=dict)  # miembro → arma
    defensa: tuple[ReglaDefensa, ...] = ()
    marca_hasta: datetime | None = None  # «atacado hace poco», visible para todos
    historial: tuple[RegistroPelea, ...] = ()  # peleas de las últimas 24 h
    nombre: str = ""  # de la organización: «Los Medina»
    nombre_anterior: str = ""  # visible para todos después de un cambio
    emblema: Emblema | None = None
    cambios_identidad: int = 0  # en la temporada
    retrato: str = ""
    peleas: dict[str, int] = field(default_factory=dict)  # en la temporada: «gano», «perdio», «escape»…
    candidatos: tuple[Candidato, ...] = ()  # los secuaces que se ofrecen hoy
    candidatos_dia: date | None = None  # día local en que se sortearon
    bienvenida: str | None = None  # paso de la bienvenida guiada; None si ya la terminó
    practica: Practica | None = None  # la pelea contra el rival de práctica

    def negocio(self, tipo: str) -> Negocio | None:
        """El negocio de ese tipo, o None si no está abierto."""
        if tipo not in TIPOS_NEGOCIO:
            raise AccionInvalida(f"no existe el negocio «{tipo}»")
        return getattr(self, tipo)


def nuevo_jugador(
    ahora: datetime, *, id: str = "", es_ia: bool = False, params: dict | None = None
) -> Jugador:
    """Un jugador recién llegado: kit inicial, barras llenas, solo el depósito y sin banda.

    El jefe arranca con la navaja del kit en la mano.
    """
    p = params or cargar()
    return Jugador(
        actualizado=ahora,
        id=id,
        es_ia=es_ia,
        creado=ahora,
        protegido=not es_ia,
        equipo={JEFE: "navaja"},
        sucio=p["jugador"]["kit_efectivo_sucio"],
        limpio=0,
        energia=float(p["energia"]["maximo_inicial"]),
        salud=float(p["salud"]["maximo"]),
        inventario=dict(p["jugador"]["kit_objetos"]),
        bienvenida=None if es_ia else "llegada",
    )
