import random
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from blot.reglas import cola
from blot.reglas.banda import contratar_secuaz
from blot.reglas.economia import avanzar
from blot.reglas.estado import (
    JEFE,
    AccionInvalida,
    Dados,
    ImprevistoPlan,
    Negocio,
    Secuaz,
    Trabajo,
    nuevo_jugador,
)
from blot.reglas.parametros import cargar
from blot.reglas.trabajos import (
    abortar,
    disponibles,
    encolar,
    imprevistos_visibles,
    responder,
)
from conftest import iguales

T0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
H = timedelta(hours=1)
M = timedelta(minutes=1)
P = cargar()
SECUACES = (Secuaz(1), Secuaz(2))


def jugador(**cambios):
    return replace(nuevo_jugador(T0), **{"sucio": 0, "inventario": {}, **cambios})


def dados(nombre, duracion=0.0, exito=0.0, botin=0.0, objetos=None, imprevistos=()):
    """Dados fijos: por defecto el trabajo más corto, exitoso, con el botín mínimo y sin objetos."""
    if objetos is None:
        objetos = (1.0,) * len(cola.tabla_objetos(nombre, P))
    return Dados(duracion, exito, botin, tuple(objetos), tuple(imprevistos))


def con_trabajo(j, nombre, t=T0, **kw):
    tr = Trabajo(id=j.proximo_id, nombre=nombre, dados=dados(nombre, **kw))
    j = replace(j, trabajos=j.trabajos + (tr,), proximo_id=j.proximo_id + 1)
    return avanzar(j, t)


def plan(tipo, momento=0.2, riesgo=0.0, herido=0.0):
    return ImprevistoPlan(tipo, momento, riesgo, herido)


def rng():
    return random.Random(1)


# --- Encolar y terminar --------------------------------------------------


def test_encolar_arranca_si_hay_banda_y_energia():
    j = encolar(jugador(), "cobrar_deuda", T0, rng())
    (tr,) = j.trabajos
    assert tr.inicio == T0
    assert tr.miembros == (JEFE,)
    assert j.energia == 100 - 8
    assert timedelta(minutes=10) <= tr.fin - T0 <= timedelta(minutes=15)


def test_trabajo_bien_hecho_paga_y_suma_maestria():
    j = con_trabajo(jugador(), "cobrar_deuda")
    assert len(avanzar(j, T0 + 9 * M).trabajos) == 1
    j = avanzar(j, T0 + 10 * M)
    assert j.trabajos == ()
    assert (j.sucio, j.respeto) == (300, 20)
    assert j.maestria == {"cobrar_deuda": 1}


def test_botin_maximo():
    j = avanzar(con_trabajo(jugador(), "cobrar_deuda", botin=1.0), T0 + H)
    assert j.sucio == 450


def test_trabajo_fallido():
    j = avanzar(con_trabajo(jugador(), "cobrar_deuda", exito=0.99), T0 + H)
    assert (j.sucio, j.respeto) == (0, 5)
    assert j.maestria == {}


# --- Cola ----------------------------------------------------------------


def test_cola_fifo_arranca_el_siguiente_al_volver_la_banda():
    j = con_trabajo(con_trabajo(jugador(), "cobrar_deuda"), "cobrar_deuda")
    assert j.trabajos[1].inicio is None
    j = avanzar(j, T0 + 10 * M)
    (tr,) = j.trabajos
    assert tr.inicio == T0 + 10 * M


def test_cola_espera_la_energia():
    j = con_trabajo(con_trabajo(jugador(energia=10.0), "cobrar_deuda"), "cobrar_deuda")
    j = avanzar(j, T0 + 1.7 * H)
    # Quedan 2 de energía; faltan 6, a 100/28 por hora: 1,68 h.
    assert j.trabajos[0].inicio == T0 + timedelta(seconds=6048)


def test_cola_llena():
    j = jugador()
    for _ in range(4):  # uno en curso y tres esperando
        j = encolar(j, "cobrar_deuda", T0, rng())
    with pytest.raises(AccionInvalida, match="cola"):
        encolar(j, "cobrar_deuda", T0, rng())


def test_secuaces_salen_antes_que_el_jefe():
    j = con_trabajo(jugador(secuaces=(Secuaz(1),)), "cobrar_deuda")
    j = con_trabajo(j, "cobrar_deuda")
    assert [tr.miembros for tr in j.trabajos] == [(1,), (JEFE,)]


def test_abortar_no_devuelve_energia():
    j = encolar(jugador(), "cobrar_deuda", T0, rng())
    j = encolar(j, "cobrar_deuda", T0, rng())
    j = abortar(j, j.trabajos[1].id, T0)  # el que esperaba
    assert len(j.trabajos) == 1
    j = abortar(j, j.trabajos[0].id, T0)  # el que estaba en curso
    assert j.trabajos == ()
    assert (j.energia, j.sucio) == (92, 0)


# --- Requisitos ----------------------------------------------------------


def test_disponibles_al_empezar():
    assert disponibles(jugador(), T0) == ["cobrar_deuda", "robar_muelle", "vender_baul"]


def test_desbloqueo_por_nivel_y_miembros():
    with pytest.raises(AccionInvalida, match="nivel 4"):
        encolar(jugador(), "extorsionar", T0, rng())
    with pytest.raises(AccionInvalida, match="miembros"):
        encolar(jugador(nivel=4), "extorsionar", T0, rng())
    j = encolar(jugador(nivel=4, secuaces=(Secuaz(1),)), "extorsionar", T0, rng())
    assert j.trabajos[0].miembros == (1, JEFE)


def test_requisito_de_herramienta():
    j = jugador(nivel=8, secuaces=SECUACES)
    with pytest.raises(AccionInvalida, match="arma_de_fuego"):
        encolar(j, "asaltar_camion", T0, rng())
    encolar(replace(j, inventario={"pistola": 1}), "asaltar_camion", T0, rng())
    with pytest.raises(AccionInvalida, match="taladro"):
        encolar(j, "abrir_contenedor", T0, rng())


def test_contextual_tiene_espera():
    j = encolar(jugador(), "robar_muelle", T0, rng())
    with pytest.raises(AccionInvalida, match="marcha"):
        encolar(j, "robar_muelle", T0, rng())
    with pytest.raises(AccionInvalida, match="disponible"):
        encolar(j, "robar_muelle", T0 + H, rng())
    encolar(j, "robar_muelle", T0 + 12 * H, rng())


def test_contratar_secuaz():
    j = contratar_secuaz(jugador(sucio=1000), T0)
    assert (j.secuaces, j.sucio) == ((Secuaz(1),), 400)
    j = contratar_secuaz(replace(j, sucio=1000), T0)
    with pytest.raises(AccionInvalida, match="lugar"):
        contratar_secuaz(replace(j, sucio=1000), T0)


# --- Maestría y botín de objetos -----------------------------------------


def test_bronce_acorta_la_duracion():
    j = con_trabajo(jugador(maestria={"cobrar_deuda": 5}), "cobrar_deuda")
    assert j.trabajos[0].fin == T0 + 9 * M


def test_plata_suma_botin():
    j = avanzar(con_trabajo(jugador(maestria={"cobrar_deuda": 15}), "cobrar_deuda"), T0 + H)
    assert j.sucio == 330


def test_oro_sube_la_chance_de_exito():
    j = jugador(maestria={"cobrar_deuda": 30})
    j = avanzar(con_trabajo(j, "cobrar_deuda", exito=0.97), T0 + H)
    assert j.sucio == 330


def test_contextual_da_objetos():
    j = avanzar(con_trabajo(jugador(), "robar_muelle", objetos=(0.0, 0.0)), T0 + H)
    assert j.inventario == {"sobre": 1}  # la adrenalina no sale en nivel 1


# --- Imprevistos ---------------------------------------------------------


def extorsion(imprevistos, **cambios):
    """Extorsionar dura 30 min con estos dados; el patrullero (momento 0.2) aparece a los 6."""
    j = jugador(nivel=4, secuaces=(Secuaz(1),), **cambios)
    return con_trabajo(j, "extorsionar", imprevistos=imprevistos)


def test_sin_respuesta_se_aplica_la_segura():
    j = extorsion([plan("patrullero")])
    assert imprevistos_visibles(avanzar(j, T0 + 5 * M), T0 + 5 * M) == []
    (v,) = imprevistos_visibles(avanzar(j, T0 + 20 * M), T0 + 20 * M)
    assert (v.tipo, v.opciones, v.objeto_bloqueado) == ("patrullero", ("arriesgada", "segura"), True)
    assert v.vence == T0 + 21 * M
    j = avanzar(j, T0 + 22 * M)
    (tr,) = j.trabajos
    assert tr.resueltos[0].opcion == "segura"
    assert tr.fin == T0 + 36 * M  # +20% de tiempo
    j = avanzar(j, T0 + 36 * M)
    assert j.trabajos == ()
    assert "patrullero" in j.libreta


def test_arriesgada_que_sale_bien():
    j = responder(extorsion([plan("patrullero", riesgo=0.1)]), 1, "arriesgada", T0 + 10 * M)
    assert j.trabajos[0].fin == T0 + 24 * M
    assert avanzar(j, T0 + 24 * M).sucio == 600


def test_arriesgada_que_sale_mal():
    j = responder(extorsion([plan("patrullero", riesgo=0.9)]), 1, "arriesgada", T0 + 10 * M)
    assert avanzar(j, T0 + H).sucio == 480


def test_objeto_solo_si_lo_descubrio():
    j = extorsion([plan("patrullero")], inventario={"sobre": 1})
    with pytest.raises(AccionInvalida):
        responder(j, 1, "objeto", T0 + 10 * M)
    j = extorsion([plan("patrullero")], inventario={"sobre": 1}, libreta=frozenset({"patrullero"}))
    (v,) = imprevistos_visibles(avanzar(j, T0 + 10 * M), T0 + 10 * M)
    assert "objeto" in v.opciones and not v.objeto_bloqueado
    j = responder(j, 1, "objeto", T0 + 10 * M)
    assert j.inventario == {"sobre": 0}
    assert j.trabajos[0].fin == T0 + 30 * M


def test_responder_antes_de_que_aparezca():
    with pytest.raises(AccionInvalida):
        responder(extorsion([plan("patrullero")]), 1, "segura", T0 + 5 * M)


def test_secuaz_herido_queda_fuera():
    j = responder(extorsion([plan("sereno", riesgo=0.9)]), 1, "arriesgada", T0 + 10 * M)
    j = avanzar(j, T0 + 30 * M)
    assert j.secuaces[0].herido_hasta == T0 + 30 * M + 6 * H
    j = con_trabajo(j, "cobrar_deuda", t=T0 + 31 * M)
    assert j.trabajos[0].miembros == (JEFE,)


def test_jefe_herido_pierde_salud():
    j = extorsion([plan("sereno", riesgo=0.9, herido=0.99)])
    j = responder(j, 1, "arriesgada", T0 + 10 * M)
    assert avanzar(j, T0 + 30 * M).salud == 75


def test_perro_segura_cancela_el_trabajo():
    j = avanzar(extorsion([plan("perro")]), T0 + 21 * M)
    assert j.trabajos == ()
    assert (j.sucio, j.maestria) == (0, {})
    assert "perro" in j.libreta


def test_el_segundo_imprevisto_espera_al_primero():
    j = jugador(nivel=8, secuaces=SECUACES, inventario={"pistola": 1})
    j = con_trabajo(j, "asaltar_camion", imprevistos=[plan("testigo", 0.2), plan("camion", 0.25)])
    # El testigo aparece a los 24 min y vence a los 39; el camión, recién después.
    (v,) = imprevistos_visibles(avanzar(j, T0 + 50 * M), T0 + 50 * M)
    assert (v.tipo, v.aparicion) == ("camion", T0 + 39 * M)


# --- Equivalencia --------------------------------------------------------


@pytest.mark.parametrize("pasos", [[30], [1] * 30, [0.1, 2.9, 7, 0.5, 19.5], [5] * 6])
def test_entrar_mas_seguido_no_cambia_los_trabajos(pasos):
    j = jugador(
        nivel=8,
        energia=40.0,  # el último trabajo tiene que esperar energía
        sucio=5000,
        secuaces=SECUACES,
        inventario={"pistola": 1, "taladro": 1},
        punto_de_venta=Negocio(),
        lavadero=Negocio(stock=1000),
        deposito=Negocio(guardia_hasta=T0 + 2 * H),
    )
    r = random.Random(7)
    for nombre in ["cobrar_deuda", "extorsionar", "abrir_contenedor", "asaltar_camion"]:
        j = encolar(j, nombre, T0, r)
    de_una = avanzar(j, T0 + 30 * H)
    t = T0
    for horas in pasos:
        t += horas * H
        j = avanzar(j, t)
    iguales(j, de_una)
    assert de_una.respeto > 0



def test_la_cola_crece_con_el_cuartel():
    lugares = [cola.lugares_cola(replace(nuevo_jugador(T0), cuartel=c), P) for c in (1, 2, 3)]
    assert lugares == P["cuartel"]["lugares_cola"]


def test_reserva_de_energia_frena_la_cola():
    from blot.reglas.progresion import recarga_energia
    from blot.reglas.trabajos import fijar_reserva_energia

    j = replace(nuevo_jugador(T0), energia=20.0)
    j = fijar_reserva_energia(j, 15, T0, params=P)
    j = encolar(j, "cobrar_deuda", T0, random.Random(1), params=P)  # cuesta 8: 20 − 8 < 15
    assert cola.en_cola(j) and not cola.en_curso(j)
    tipo, cuando = cola.estado_cabeza(j, T0, P)
    assert tipo == "energia"
    costo = P["trabajos"]["energia_por_nivel"][0]
    horas = (costo + 15 - 20) / recarga_energia(j, P)
    assert abs((cuando - T0).total_seconds() / 3600 - horas) < 1 / 3600
    j = fijar_reserva_energia(j, 0, T0, params=P)  # bajarla destraba
    assert cola.en_curso(j)
    with pytest.raises(AccionInvalida):
        fijar_reserva_energia(j, 10_000, T0, params=P)
    alta = replace(nuevo_jugador(T0), energia=20.0, reserva_energia=99.0)
    alta = encolar(alta, "cobrar_deuda", T0, random.Random(1), params=P)
    assert cola.estado_cabeza(alta, T0, P) == ("reserva", None)


def test_candidatos_del_dia_y_contratar_uno():
    import random

    from blot.reglas.banda import renovar_candidatos
    from blot.reglas.temporada import fecha_local

    P = cargar()
    j = renovar_candidatos(jugador(sucio=2000), T0, random.Random(3), params=P)
    assert len(j.candidatos) == P["secuaces"]["candidatos_por_dia"]
    assert len({c.retrato for c in j.candidatos}) == len(j.candidatos)
    for c in j.candidatos:  # el nombre coincide con el género del retrato
        genero = P["nombres"]["retratos"]["secuaces"][c.retrato]
        assert c.nombre in P["nombres"]["secuaces"][f"nombres_{genero}"]
    assert renovar_candidatos(j, T0 + timedelta(hours=1), random.Random(9), params=P) == j  # mismo día

    elegido = j.candidatos[1]
    j = contratar_secuaz(j, T0, candidato=1, params=P)
    assert j.secuaces[-1].nombre == f"{elegido.nombre} {elegido.apellido}"
    assert j.secuaces[-1].retrato == elegido.retrato
    assert elegido not in j.candidatos and len(j.candidatos) == 2

    manana = T0 + timedelta(days=1)
    with pytest.raises(AccionInvalida):  # los de ayer ya no están
        contratar_secuaz(j, manana, candidato=0, params=P)
    j = renovar_candidatos(j, manana, random.Random(4), params=P)
    assert j.candidatos_dia == fecha_local(manana, P) and len(j.candidatos) == 3


def test_ficha_del_trabajo_con_la_maestria():
    from dataclasses import replace as _replace
    from blot.reglas.trabajos import ficha
    j = nuevo_jugador(T0, params=P)
    f = ficha(j, "robar_muelle", T0, params=P)
    t = P["trabajos"]
    assert f["minutos"] == t["duracion_minutos"][0] and f["botin"] == t["botin_por_nivel"][0]
    assert f["exito"] == t["exito_por_nivel"][0] and f["motivo"] is None and f["escalon"] == 0
    assert f["siguiente_escalon"] == P["maestria"]["bronce"][0]
    oro = _replace(j, maestria={"robar_muelle": P["maestria"]["oro"][0]})
    g = ficha(oro, "robar_muelle", T0, params=P)
    assert g["escalon"] == 3 and g["siguiente_escalon"] is None
    assert g["minutos"][1] < f["minutos"][1] and g["botin"][1] > f["botin"][1] and g["exito"] > f["exito"]
    assert ficha(j, "asaltar_camion", T0, params=P)["motivo"].startswith("se desbloquea")
