import random
from datetime import datetime, timezone

import pytest

from blot.reglas.estado import AccionInvalida, Emblema, nuevo_jugador
from blot.reglas.organizacion import cambiar_identidad, fundar, identidad_ia
from blot.reglas.parametros import cargar

P = cargar()
T0 = datetime(2026, 12, 1, 13, tzinfo=timezone.utc)
ANCLA = Emblema("circulo", "ocre", "lleno", simbolo="ancla")


def nuevo():
    return nuevo_jugador(T0, id="a", params=P)


def test_fundar_con_nombre_y_emblema():
    j = fundar(nuevo(), "  Los   del Dique ", ANCLA, T0, params=P)
    assert j.nombre == "Los del Dique" and j.emblema == ANCLA
    with pytest.raises(AccionInvalida):
        fundar(j, "Otros", ANCLA, T0, params=P)  # ya tiene


def test_nombre_y_emblema_unicos():
    with pytest.raises(AccionInvalida, match="nombre"):
        fundar(nuevo(), "los MÉDINA", ANCLA, T0, nombres_ocupados={"Los Medina"}, params=P)
    with pytest.raises(AccionInvalida, match="emblema"):
        fundar(nuevo(), "Los Paz", ANCLA, T0, emblemas_ocupados={ANCLA}, params=P)
    otro_estilo = Emblema("circulo", "ocre", "contorno", simbolo="ancla")
    assert fundar(nuevo(), "Los Paz", otro_estilo, T0, emblemas_ocupados={ANCLA}, params=P)


@pytest.mark.parametrize("emblema", [
    Emblema("mancha", "ocre", "lleno", simbolo="ancla"),     # marco bloqueado en el MVP
    Emblema("circulo", "rojo", "lleno", simbolo="ancla"),
    Emblema("circulo", "ocre", "lleno"),                      # sin símbolo ni iniciales
    Emblema("circulo", "ocre", "lleno", simbolo="ancla", iniciales="LM"),
    Emblema("circulo", "ocre", "lleno", iniciales="L"),
    Emblema("circulo", "ocre", "lleno", iniciales="kkk"),
])
def test_emblemas_invalidos(emblema):
    with pytest.raises(AccionInvalida):
        fundar(nuevo(), "Los Paz", emblema, T0, params=P)


def test_iniciales_en_mayusculas():
    j = fundar(nuevo(), "Los Paz", Emblema("rombo", "lila", "lleno", iniciales="lp"), T0, params=P)
    assert j.emblema.iniciales == "LP"


@pytest.mark.parametrize("iniciales", ["hdp", "SS", "xss", "KKK", "aaa"])
def test_el_filtro_de_iniciales(iniciales):
    with pytest.raises(AccionInvalida, match="no se pueden usar"):
        fundar(nuevo(), "Los Paz", Emblema("rombo", "lila", "lleno", iniciales=iniciales), T0, params=P)


def test_iniciales_comunes_pasan_el_filtro():
    for iniciales in ("LM", "LDD", "JPS", "AB"):
        fundar(nuevo(), "Los Paz", Emblema("rombo", "lila", "lleno", iniciales=iniciales), T0, params=P)


def test_un_cambio_gratis_y_el_nombre_anterior_a_la_vista():
    j = fundar(nuevo(), "Los Paz", ANCLA, T0, params=P)
    j = cambiar_identidad(j, T0, nombre="Los de la Boya", nombres_ocupados={"Los Paz"}, params=P)
    assert (j.nombre, j.nombre_anterior) == ("Los de la Boya", "Los Paz")
    with pytest.raises(AccionInvalida, match="cambio"):
        cambiar_identidad(j, T0, emblema=Emblema("rombo", "lila", "lleno", simbolo="ojo"), params=P)


def test_cambiar_solo_el_emblema_puede_conservar_su_propio_lugar():
    j = fundar(nuevo(), "Los Paz", ANCLA, T0, params=P)
    contorno = Emblema("circulo", "ocre", "contorno", simbolo="ancla")
    j = cambiar_identidad(j, T0, emblema=contorno, emblemas_ocupados={ANCLA}, params=P)
    assert j.emblema == contorno and j.nombre_anterior == ""


def test_la_ia_recibe_identidad_libre():
    ocupado = {"Los Medina"}
    ia = identidad_ia(nuevo_jugador(T0, es_ia=True, params=P), random.Random(2),
                      nombres_ocupados=ocupado, emblemas_ocupados={ANCLA}, params=P)
    assert ia.nombre and ia.nombre != "Los Medina" and "familia" not in ia.nombre.lower()
    assert ia.emblema != ANCLA and ia.emblema.simbolo in P["organizacion"]["simbolos"]
    assert ia.retrato in P["nombres"]["retratos"]["lideres"]


def test_el_jefe_elige_su_retrato():
    j = fundar(nuevo(), "Los Paz", ANCLA, T0, retrato="jugador_04", params=P)
    assert j.retrato == "jugador_04"
    with pytest.raises(AccionInvalida, match="retrato"):
        fundar(nuevo(), "Los Paz", ANCLA, T0, retrato="lider_01", params=P)
