"""Combate del MVP: pelea por rondas, defensa programada, golpes y reglas de PvP.

Una pelea se juega en tres pasos, todos en el mismo instante:

1. `iniciar`: valida el blanco, cobra la energía y arma la pelea.
2. `jugar_ronda`, tantas veces como haga falta: el atacante elige atacar,
   usar un objeto o escapar; después se aplica la defensa programada del rival
   y se resuelve el choque con la fórmula.
3. `cerrar`: aplica el resultado a los dos jugadores (botín, marca, heridos,
   respeto, poderío e historial).

La pelea vive en un objeto aparte (`Pelea`) y no en el estado del jugador,
porque dura lo que dura la sesión del atacante.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from blot.reglas import cola
from blot.reglas.estado import (
    JEFE,
    AccionInvalida,
    Jugador,
    Negocio,
    RegistroPelea,
    ReglaDefensa,
)
from blot.reglas.parametros import cargar
from blot.reglas.produccion import HORAS_DIA, capacidad_lavadero, ventas_punto
from blot.reglas.progresion import sumar_respeto
from blot.reglas.tiempo import avanzar

CONDICIONES = ("salud_bajo_50", "salud_bajo_30", "primera_ronda", "uso_objeto", "en_negocio")
ACCIONES = ("venda", "adrenalina", "bomba_humo", "resguardar_caja", "llamar_banda")
OBJETOS_PELEA = ("venda", "adrenalina", "bomba_humo")
CONSUMIBLES = ("venda", "adrenalina", "bomba_humo", "sobre", "ganzua")  # los que se pueden robar
DIA = timedelta(days=1)
NEGOCIOS_CON_PLATA = ("punto_de_venta", "lavadero")  # los únicos que se pueden golpear


def probabilidad_victoria(ataque: float, defensa: float, *, params: dict | None = None) -> float:
    """Probabilidad de que gane el atacante.

    P = A^k / (A^k + (v·D)^k), con v la ventaja del defensor,
    recortada entre el mínimo y el máximo de los parámetros.
    """
    c = (params or cargar())["combate"]
    k = c["k"]
    a = ataque**k
    d = (c["ventaja_defensor"] * defensa) ** k
    if a + d == 0:
        return 0.5
    p = a / (a + d)
    return min(max(p, c["probabilidad_min"]), c["probabilidad_max"])


# --- Poder ---------------------------------------------------------------


def poder_arma(arma: str | None, enfoque: str | None, p: dict) -> float:
    """Lo que suma un arma; el enfoque del atacante la potencia o la debilita."""
    if arma is None:
        return 0.0
    d = p["armas"]["catalogo"][arma]
    if enfoque is None:
        return float(d["poder"])
    mods = p["combate"]["enfoques"][enfoque]
    mod = mods[d["linea"]] * (mods["silenciada"] if d.get("silenciada") else 1.0)
    return d["poder"] * mod


def poder_miembro(j: Jugador, miembro: int, enfoque: str | None, p: dict) -> float:
    base = p["jugador"]["poder_base"] if miembro == JEFE else p["secuaces"]["poder_base"]
    return base + poder_arma(j.equipo.get(miembro), enfoque, p)


def miembros_en_casa(j: Jugador, t: datetime) -> list[int]:
    """Los que pueden pelear: ni en un trabajo ni heridos."""
    return cola.miembros_libres(j, t)


def poder_banda(j: Jugador, miembros: list[int], enfoque: str | None, p: dict) -> float:
    return sum(poder_miembro(j, m, enfoque, p) for m in miembros)


def poder_guardia(n: Negocio, p: dict) -> float:
    """Base + arma, por la ventaja de defender una posición conocida."""
    g = p["guardia"]
    return (g["poder_base"] + poder_arma(n.guardia_arma, None, p)) * g["multiplicador"]


# --- Reglas de PvP -------------------------------------------------------


def es_novato(j: Jugador, ahora: datetime, p: dict) -> bool:
    """Protección del arranque: hasta el nivel 5 o las primeras 48 h, lo que pase antes."""
    if j.es_ia or not j.protegido or j.creado is None:
        return False
    v = p["pvp"]
    return j.nivel < v["novato_nivel"] and ahora < j.creado + timedelta(hours=v["novato_horas"])


def _recientes(j: Jugador, ahora: datetime) -> list[RegistroPelea]:
    return [r for r in j.historial if r.cuando > ahora - DIA]


def es_venganza(atacante: Jugador, defensor: Jugador, ahora: datetime) -> bool:
    """El defensor atacó al atacante en las últimas 24 h."""
    return any(
        r.rival == defensor.id and r.rol == "defensa" for r in _recientes(atacante, ahora)
    )


def en_rango(atacante: Jugador, defensor: Jugador, p: dict) -> bool:
    """±3 niveles o ±30% del nivel del atacante, lo que sea mayor."""
    v = p["pvp"]
    margen = max(v["rango_niveles"], v["rango_porcentaje"] * atacante.nivel)
    return abs(defensor.nivel - atacante.nivel) <= margen


def motivo_no_puede_atacar(
    atacante: Jugador, defensor: Jugador, ahora: datetime, negocio: str | None, p: dict
) -> str | None:
    """Por qué el atacante no puede atacar a ese blanco ahora, o None si puede."""
    c = p["combate"]
    if atacante.id == defensor.id:
        return "no te podés atacar a vos mismo"
    if atacante.salud < p["salud"]["minimo_para_atacar"]:
        return f"hacen falta {p['salud']['minimo_para_atacar']} de salud"
    energia = c["energia_golpe"] if negocio else c["energia_ataque"]
    if atacante.energia < energia:
        return f"hacen falta {energia} de energía"
    if es_novato(defensor, ahora, p):
        return "el rival tiene protección de novato"
    if not en_rango(atacante, defensor, p) and not es_venganza(atacante, defensor, ahora):
        return "el rival está fuera de rango"
    if negocio is not None and defensor.negocio(negocio) is None:
        return f"el rival no tiene {negocio}"
    if negocio is not None and negocio not in NEGOCIOS_CON_PLATA:
        return "el depósito guarda mercadería, no plata: no hay nada que llevarse"
    return None


def programar_defensa(
    j: Jugador, reglas: list[ReglaDefensa], *, params: dict | None = None
) -> Jugador:
    """Guarda las reglas de defensa; se revisan en orden y se aplica la primera que se cumple."""
    p = params or cargar()
    if len(reglas) > p["combate"]["reglas_defensa"]:
        raise AccionInvalida(f"se pueden programar hasta {p['combate']['reglas_defensa']} reglas")
    for r in reglas:
        if r.condicion not in CONDICIONES:
            raise AccionInvalida(f"condición desconocida: «{r.condicion}»")
        if r.accion not in ACCIONES:
            raise AccionInvalida(f"acción desconocida: «{r.accion}»")
    return replace(j, defensa=tuple(reglas))


# --- La pelea ------------------------------------------------------------


@dataclass(frozen=True)
class Lado:
    id: str
    poder: float
    salud: float
    objetos: dict[str, int]  # lo que puede usar en la pelea
    miembros: tuple[int, ...] = ()
    usados: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Ronda:
    numero: int
    accion: str
    objeto: str | None
    defensa: str | None  # acción de la regla del defensor que se aplicó
    probabilidad: float | None
    gano_atacante: bool | None
    salud_atacante: float
    salud_defensor: float


@dataclass(frozen=True)
class Pelea:
    tipo: str  # "ataque" o "golpe"
    negocio: str | None
    atacante: Lado
    defensor: Lado
    reglas: tuple[ReglaDefensa, ...]
    refuerzo: float = 0.0  # poder de la banda en casa del defensor (solo golpes)
    banda_llamada: bool = False
    caja_resguardada: bool = False
    rondas: tuple[Ronda, ...] = ()
    final: str | None = None  # "gana_atacante", "gana_defensor", "escape" o "humo"


def _objetos_pelea(j: Jugador) -> dict[str, int]:
    return {o: j.inventario.get(o, 0) for o in OBJETOS_PELEA if j.inventario.get(o, 0) > 0}


def iniciar(
    atacante: Jugador,
    defensor: Jugador,
    ahora: datetime,
    *,
    enfoque: str = "frontal",
    negocio: str | None = None,
    params: dict | None = None,
) -> tuple[Jugador, Jugador, Pelea]:
    """Arma la pelea: un ataque al jugador o, con `negocio`, un golpe a ese negocio."""
    p = params or cargar()
    if enfoque not in p["combate"]["enfoques"]:
        raise AccionInvalida(f"enfoque desconocido: «{enfoque}»")
    atacante = avanzar(atacante, ahora, params=p)
    defensor = avanzar(defensor, ahora, params=p)
    motivo = motivo_no_puede_atacar(atacante, defensor, ahora, negocio, p)
    if motivo is not None:
        raise AccionInvalida(motivo)

    c = p["combate"]
    energia = c["energia_golpe"] if negocio else c["energia_ataque"]
    atacante = replace(
        atacante,
        energia=atacante.energia - energia,
        protegido=atacante.protegido and defensor.es_ia,  # atacar a un jugador quita la protección
    )
    miembros_atk = miembros_en_casa(atacante, ahora)
    lado_atk = Lado(
        id=atacante.id,
        poder=poder_banda(atacante, miembros_atk, enfoque, p),
        salud=atacante.salud,
        objetos=_objetos_pelea(atacante),
        miembros=tuple(miembros_atk),
    )
    miembros_def = miembros_en_casa(defensor, ahora)
    poder_def = poder_banda(defensor, miembros_def, None, p)

    if negocio is None:
        lado_def = Lado(defensor.id, poder_def, defensor.salud, _objetos_pelea(defensor),
                        tuple(miembros_def))
        return atacante, defensor, Pelea("ataque", None, lado_atk, lado_def, defensor.defensa)

    n = defensor.negocio(negocio)
    if not n.defendido(ahora):
        # Sin guardia, el golpe sale bien solo.
        lado_def = Lado(defensor.id, 0.0, defensor.salud, {})
        return atacante, defensor, Pelea("golpe", negocio, lado_atk, lado_def, (),
                                         final="gana_atacante")
    lado_def = Lado(defensor.id, poder_guardia(n, p), defensor.salud, _objetos_pelea(defensor),
                    tuple(miembros_def))
    refuerzo = poder_def * p["guardia"]["refuerzo_banda"]
    pelea = Pelea("golpe", negocio, lado_atk, lado_def, defensor.defensa, refuerzo=refuerzo)
    return atacante, defensor, pelea


def _usar(lado: Lado, objeto: str, p: dict) -> tuple[Lado, float]:
    """Gasta un objeto y devuelve cuánto rinde: la segunda vez en la pelea, la mitad."""
    usos = lado.usados.get(objeto, 0)
    lado = replace(
        lado,
        objetos={**lado.objetos, objeto: lado.objetos[objeto] - 1},
        usados={**lado.usados, objeto: usos + 1},
    )
    return lado, 1.0 if usos == 0 else p["objetos"]["efecto_repetido"]


def _curar(lado: Lado, factor: float, p: dict) -> Lado:
    maximo = float(p["salud"]["maximo"])
    return replace(lado, salud=min(maximo, lado.salud + p["combate"]["venda_salud"] * factor))


def _cumple(cond: str, pelea: Pelea, numero: int, objeto_atacante: str | None, p: dict) -> bool:
    maximo = p["salud"]["maximo"]
    salud = pelea.defensor.salud
    return {
        "salud_bajo_50": salud < 0.5 * maximo,
        "salud_bajo_30": salud < 0.3 * maximo,
        "primera_ronda": numero == 1,
        "uso_objeto": objeto_atacante is not None,
        "en_negocio": pelea.tipo == "golpe",
    }[cond]


def _aplicable(accion: str, pelea: Pelea) -> bool:
    if accion in OBJETOS_PELEA:
        return pelea.defensor.objetos.get(accion, 0) > 0
    if accion == "resguardar_caja":
        return not pelea.caja_resguardada
    if accion == "llamar_banda":
        return pelea.tipo == "golpe" and not pelea.banda_llamada and pelea.refuerzo > 0
    return False


def _defensa_programada(
    pelea: Pelea, numero: int, objeto_atacante: str | None, p: dict
) -> tuple[Pelea, str | None, float]:
    """Aplica la primera regla que se cumple. Devuelve la pelea, la acción y la adrenalina."""
    for regla in pelea.reglas:
        if not (_cumple(regla.condicion, pelea, numero, objeto_atacante, p)
                and _aplicable(regla.accion, pelea)):
            continue
        accion = regla.accion
        if accion == "resguardar_caja":
            return replace(pelea, caja_resguardada=True), accion, 0.0
        if accion == "llamar_banda":
            return replace(pelea, banda_llamada=True), accion, 0.0
        defensor, factor = _usar(pelea.defensor, accion, p)
        if accion == "venda":
            defensor = _curar(defensor, factor, p)
            return replace(pelea, defensor=defensor), accion, 0.0
        if accion == "adrenalina":
            return replace(pelea, defensor=defensor), accion, p["objetos"]["adrenalina_ataque"] * factor
        return replace(pelea, defensor=defensor, final="humo"), accion, 0.0  # bomba de humo
    return pelea, None, 0.0


def jugar_ronda(
    pelea: Pelea,
    accion: str,
    rng: random.Random,
    *,
    objeto: str | None = None,
    params: dict | None = None,
) -> Pelea:
    """Una ronda: «atacar» (con venda o adrenalina opcional) o «escapar» (con bomba de humo opcional)."""
    p = params or cargar()
    c = p["combate"]
    if pelea.final is not None:
        raise AccionInvalida("la pelea ya terminó")
    validos = {"atacar": ("venda", "adrenalina"), "escapar": ("bomba_humo",)}
    if accion not in validos:
        raise AccionInvalida(f"acción desconocida: «{accion}»")
    if objeto is not None:
        if objeto not in validos[accion]:
            raise AccionInvalida(f"no se puede usar {objeto} para {accion}")
        if pelea.atacante.objetos.get(objeto, 0) <= 0:
            raise AccionInvalida(f"no tenés {objeto}")

    numero = len(pelea.rondas) + 1
    atk = pelea.atacante
    factor = 1.0
    if objeto is not None:
        atk, factor = _usar(atk, objeto, p)

    def registrar(pl: Pelea, defensa=None, prob=None, gano=None) -> Pelea:
        ronda = Ronda(numero, accion, objeto, defensa, prob, gano,
                      pl.atacante.salud, pl.defensor.salud)
        return replace(pl, rondas=pl.rondas + (ronda,))

    if accion == "escapar":
        if objeto == "bomba_humo" or rng.random() < c["escape"]:
            return registrar(replace(pelea, atacante=atk, final="escape"))
        # Escape fallido: recibe el golpe de la ronda.
        atk = replace(atk, salud=max(0.0, atk.salud - c["danio_ronda"]))
        final = "gana_defensor" if atk.salud <= 0 else None
        return registrar(replace(pelea, atacante=atk, final=final), gano=False)

    adrenalina_atk = 0.0
    if objeto == "venda":
        atk = _curar(atk, factor, p)
    elif objeto == "adrenalina":
        adrenalina_atk = p["objetos"]["adrenalina_ataque"] * factor
    pelea = replace(pelea, atacante=atk)

    pelea, defensa, adrenalina_def = _defensa_programada(pelea, numero, objeto, p)
    if pelea.final == "humo":
        return registrar(pelea, defensa)

    ataque = pelea.atacante.poder * (1 + adrenalina_atk)
    poder_def = pelea.defensor.poder + (pelea.refuerzo if pelea.banda_llamada else 0.0)
    resguardo = 1 + p["objetos"]["resguardar_caja_defensa"] if pelea.caja_resguardada else 1.0
    defensa_total = poder_def * (1 + adrenalina_def) * resguardo
    prob = probabilidad_victoria(ataque, defensa_total, params=p)
    gano = rng.random() < prob

    danio = c["danio_ronda"]
    atk, de = pelea.atacante, pelea.defensor
    if gano:
        de = replace(de, salud=max(0.0, de.salud - danio))
    else:
        atk = replace(atk, salud=max(0.0, atk.salud - danio))
    final = "gana_atacante" if de.salud <= 0 else "gana_defensor" if atk.salud <= 0 else None
    return registrar(replace(pelea, atacante=atk, defensor=de, final=final), defensa, prob, gano)


# --- Cierre --------------------------------------------------------------


@dataclass(frozen=True)
class Resultado:
    final: str
    botin: int  # lo que pasó del defensor al atacante; negativo si fue al revés
    respeto_atacante: int
    respeto_defensor: int
    objeto_robado: str | None
    heridos: tuple[int, ...]  # secuaces del que perdió


def _gastar_objetos(j: Jugador, lado: Lado) -> Jugador:
    inventario = dict(j.inventario)
    for objeto, usos in lado.usados.items():
        inventario[objeto] = inventario.get(objeto, 0) - usos
    return replace(j, inventario=inventario)


def _factor_nivel(propio: int, rival: int, p: dict) -> float:
    v = p["pvp"]
    lo, hi = v["respeto_factor"]
    return min(hi, max(lo, 1 + v["respeto_por_nivel"] * (rival - propio)))


def _factor_defensor(defensor: Jugador, ahora: datetime, p: dict) -> float:
    """Lo que protege al defensor en ataques y golpes: mitad si está marcado, nada si llegó al tope."""
    v = p["pvp"]
    perdidas = sum(1 for r in _recientes(defensor, ahora) if r.rol == "defensa" and r.plata < 0)
    if perdidas >= v["tope_derrotas_diarias"]:
        return 0.0
    if defensor.marca_hasta is not None and defensor.marca_hasta > ahora:
        return v["marca_botin"]
    return 1.0


def _porcentaje_botin(atacante: Jugador, defensor: Jugador, ahora: datetime, p: dict) -> float:
    """10% del sucio, menos si ya lo atacaste hoy; mitad si está marcado; nada si llegó al tope."""
    v = p["pvp"]
    previos = sum(
        1 for r in _recientes(atacante, ahora)
        if r.rival == defensor.id and r.rol == "ataque" and r.tipo == "ataque"
    )
    escala = v["ataques_repetidos"]
    return escala[min(previos, len(escala) - 1)] * _factor_defensor(defensor, ahora, p)


def _guardado(tipo: str, n: Negocio) -> float:
    """La plata del negocio que un golpe puede tocar, antes de lo bajo llave.

    En el punto de venta, la caja sin cobrar. En el lavadero, el sucio cargado
    que espera lavarse: lo ya lavado es limpio y está a salvo. El depósito
    guarda mercadería, no plata.
    """
    if tipo == "punto_de_venta":
        return n.caja
    if tipo == "lavadero":
        return n.stock
    return 0.0


def bajo_llave(tipo: str, n: Negocio, p: dict) -> float:
    """Lo que no se roba: las primeras horas de producción sin cobrar, a su ritmo.

    Es un tope: «Bajo llave: $X» muestra el menor entre esto y lo guardado.
    """
    e = p["economia"]
    if tipo == "punto_de_venta":
        por_hora = ventas_punto(n.nivel, p) * e["precio_caja"]
    elif tipo == "lavadero":
        por_hora = capacidad_lavadero(n.nivel, p) / HORAS_DIA
    else:
        por_hora = 0.0
    return min(_guardado(tipo, n), p["pvp"]["bajo_llave_horas"] * por_hora)


def expuesto(tipo: str, n: Negocio, p: dict) -> float:
    """La parte de lo guardado que un golpe puede llevarse."""
    return _guardado(tipo, n) - bajo_llave(tipo, n, p)


def _porcentaje_golpe(defensor: Jugador, ahora: datetime, p: dict) -> float:
    """50% de la caja sin cobrar, con la marca y el tope del defensor."""
    return p["pvp"]["botin_golpe"] * _factor_defensor(defensor, ahora, p)


def botin_posible(
    atacante: Jugador,
    defensor: Jugador,
    ahora: datetime,
    negocio: str | None = None,
    *,
    params: dict | None = None,
) -> int:
    """Lo que se lleva el atacante si gana.

    No cuenta las defensas secretas del rival (resguardar la caja, bomba de humo).
    """
    p = params or cargar()
    defensor = avanzar(defensor, ahora, params=p)
    if negocio is not None:
        n = defensor.negocio(negocio)
        if n is None:
            return 0
        return math.floor(expuesto(negocio, n, p) * _porcentaje_golpe(defensor, ahora, p))
    return math.floor(defensor.sucio * _porcentaje_botin(atacante, defensor, ahora, p))


def _herir(j: Jugador, candidatos: tuple[int, ...], ahora: datetime, rng: random.Random,
           p: dict) -> tuple[Jugador, tuple[int, ...]]:
    secuaces = [m for m in candidatos if m != JEFE]
    if not secuaces or rng.random() >= p["combate"]["herido_al_perder"]:
        return j, ()
    herido = secuaces[min(int(rng.random() * len(secuaces)), len(secuaces) - 1)]
    hasta = ahora + timedelta(hours=p["secuaces"]["horas_recuperacion_herido"])
    return replace(j, secuaces=tuple(
        replace(s, herido_hasta=hasta) if s.id == herido else s for s in j.secuaces
    )), (herido,)


def _robar_objeto(ganador: Jugador, perdedor: Jugador, rng: random.Random,
                  p: dict) -> tuple[Jugador, Jugador, str | None]:
    disponibles = [o for o in CONSUMIBLES if perdedor.inventario.get(o, 0) > 0]
    if not disponibles or rng.random() >= p["combate"]["chance_robar_objeto"]:
        return ganador, perdedor, None
    objeto = disponibles[min(int(rng.random() * len(disponibles)), len(disponibles) - 1)]
    perdedor = replace(perdedor, inventario={**perdedor.inventario,
                                             objeto: perdedor.inventario[objeto] - 1})
    ganador = replace(ganador, inventario={**ganador.inventario,
                                           objeto: ganador.inventario.get(objeto, 0) + 1})
    return ganador, perdedor, objeto


def _contar(peleas: dict[str, int], resultado: str) -> dict[str, int]:
    """Suma la pelea al conteo de la temporada, para el resumen del cierre."""
    return {**peleas, resultado: peleas.get(resultado, 0) + 1}


def cerrar(
    atacante: Jugador,
    defensor: Jugador,
    pelea: Pelea,
    ahora: datetime,
    rng: random.Random,
    *,
    params: dict | None = None,
) -> tuple[Jugador, Jugador, Resultado]:
    """Aplica el resultado de una pelea terminada a los dos jugadores."""
    p = params or cargar()
    if pelea.final is None:
        raise AccionInvalida("la pelea no terminó")
    v, c, rk = p["pvp"], p["combate"], p["ranking"]
    atacante = avanzar(atacante, ahora, params=p)
    defensor = avanzar(defensor, ahora, params=p)
    venganza = es_venganza(atacante, defensor, ahora)
    pct_atacante = _porcentaje_botin(atacante, defensor, ahora, p)
    pct_golpe = _porcentaje_golpe(defensor, ahora, p)
    victorias_previas = sum(
        1 for r in _recientes(atacante, ahora)
        if r.rival == defensor.id and r.rol == "ataque" and r.resultado == "gano"
    )

    # Salud y objetos gastados en la pelea.
    atacante = _gastar_objetos(replace(atacante, salud=pelea.atacante.salud), pelea.atacante)
    defensor = _gastar_objetos(replace(defensor, salud=pelea.defensor.salud), pelea.defensor)

    final = pelea.final
    golpe = pelea.tipo == "golpe"
    botin = 0
    heridos: tuple[int, ...] = ()
    objeto = None

    # Plata.
    if final in ("gana_atacante", "humo"):
        mitad_humo = c["humo_botin"] if final == "humo" else 1.0
        resguardo = p["objetos"]["resguardar_caja_botin"] if pelea.caja_resguardada else 1.0
        if golpe:
            n = defensor.negocio(pelea.negocio)
            botin = math.floor(expuesto(pelea.negocio, n, p) * pct_golpe * resguardo * mitad_humo)
            if pelea.negocio == "lavadero":
                n = replace(n, stock=n.stock - botin)  # se lo llevan antes de lavarse
            else:
                n = replace(n, caja=n.caja - botin)
            if final == "gana_atacante" and n.defendido(ahora):
                n = replace(n, guardia_herido_hasta=ahora + timedelta(hours=c["horas_herida_guardia"]))
            defensor = replace(defensor, **{pelea.negocio: n})
        else:
            botin = math.floor(defensor.sucio * pct_atacante * resguardo * mitad_humo)
            defensor = replace(defensor, sucio=defensor.sucio - botin)
        atacante = replace(atacante, sucio=atacante.sucio + botin)
    elif final == "gana_defensor":
        perdida = math.floor(atacante.sucio * v["botin_efectivo_sucio"])
        atacante = replace(atacante, sucio=atacante.sucio - perdida)
        defensor = replace(defensor, sucio=defensor.sucio + perdida)
        botin = -perdida

    # Marca, heridos y objeto robado: solo cuando alguien gana.
    marca = ahora + timedelta(hours=v["marca_horas"])
    if final == "gana_atacante":
        defensor = replace(defensor, marca_hasta=marca)
        if not golpe:
            defensor, heridos = _herir(defensor, pelea.defensor.miembros, ahora, rng, p)
            atacante, defensor, objeto = _robar_objeto(atacante, defensor, rng, p)
    elif final == "gana_defensor":
        atacante = replace(atacante, marca_hasta=marca)
        atacante, heridos = _herir(atacante, pelea.atacante.miembros, ahora, rng, p)
        defensor, atacante, objeto = _robar_objeto(defensor, atacante, rng, p)

    # Respeto y poderío.
    resp_atk = resp_def = 0.0
    ia = rk["victorias_ia"]
    if final == "gana_atacante":
        resp_atk = v["respeto_victoria"] * _factor_nivel(atacante.nivel, defensor.nivel, p)
        if venganza:
            resp_atk *= 1 + v["venganza_respeto"]
        if golpe:
            resp_atk *= v["golpe_respeto"]
        resp_def = v["respeto_derrota"]
        escala = rk["poderio_repetido"]
        puntos = (rk["poderio_victoria"] * _factor_nivel(atacante.nivel, defensor.nivel, p)
                  * escala[min(victorias_previas, len(escala) - 1)])
        if golpe:
            puntos *= rk["poderio_golpe"]
        if defensor.es_ia:
            puntos *= ia
        atacante = replace(atacante, poderio=atacante.poderio + puntos)
    elif final in ("gana_defensor", "escape"):
        if final == "gana_defensor":
            resp_def = v["respeto_victoria"] * _factor_nivel(defensor.nivel, atacante.nivel, p)
            resp_atk = v["respeto_derrota"]
        puntos = rk["poderio_defensa"] * (ia if atacante.es_ia else 1.0)
        defensor = replace(defensor, poderio=defensor.poderio + puntos)
    atacante = sumar_respeto(atacante, resp_atk, p)
    defensor = sumar_respeto(defensor, resp_def, p)

    # Historial de las últimas 24 h.
    resultado_atk = {"gana_atacante": "gano", "gana_defensor": "perdio"}.get(final, final)
    resultado_def = {"gana_atacante": "perdio", "gana_defensor": "gano"}.get(final, final)
    atacante = replace(atacante, historial=tuple(_recientes(atacante, ahora)) + (
        RegistroPelea(defensor.id, ahora, "ataque", pelea.tipo, resultado_atk, botin),),
        peleas=_contar(atacante.peleas, resultado_atk))
    defensor = replace(defensor, historial=tuple(_recientes(defensor, ahora)) + (
        RegistroPelea(atacante.id, ahora, "defensa", pelea.tipo, resultado_def, -botin),),
        peleas=_contar(defensor.peleas, resultado_def))

    return atacante, defensor, Resultado(
        final, botin, math.floor(resp_atk), math.floor(resp_def), objeto, heridos
    )
