from dataclasses import replace
from datetime import datetime, timezone

import pytest

from blot.reglas.estado import AccionInvalida, Emblema, nuevo_jugador
from blot.reglas.parametros import cargar
from blot.servidor.repositorio import Repositorio

P = cargar()
T0 = datetime(2026, 12, 1, 13, tzinfo=timezone.utc)
ANCLA = Emblema("circulo", "ocre", "lleno", simbolo="ancla")


@pytest.fixture
def repo():
    r = Repositorio()
    r.crear_tablas()
    return r


def test_invitacion_crea_jugador_y_token(repo):
    codigo, = repo.crear_invitaciones(1)
    token = repo.canjear(codigo.lower(), nuevo_jugador(T0, id="a", params=P), T0)
    assert repo.id_por_token(token) == "a"
    assert repo.id_por_token("otro") is None
    assert repo.leer("a") == nuevo_jugador(T0, id="a", params=P)
    with pytest.raises(AccionInvalida, match="ya se usó"):
        repo.canjear(codigo, nuevo_jugador(T0, id="b", params=P), T0)
    with pytest.raises(AccionInvalida, match="no existe"):
        repo.canjear("NOPE", nuevo_jugador(T0, id="b", params=P), T0)


def test_bloquear_guarda_al_salir_y_descarta_si_falla(repo):
    repo.agregar(nuevo_jugador(T0, id="a", params=P))
    repo.agregar(nuevo_jugador(T0, id="b", params=P))
    with repo.bloquear("b", "a") as lote:
        lote.guardar(replace(lote["a"], sucio=1))
    assert repo.leer("a").sucio == 1
    with pytest.raises(AccionInvalida):
        with repo.bloquear("a") as lote:
            lote.guardar(replace(lote["a"], sucio=99))
            raise AccionInvalida("algo salió mal")
    assert repo.leer("a").sucio == 1  # no quedó nada a medias


def test_la_base_impide_nombres_y_emblemas_repetidos(repo):
    repo.agregar(replace(nuevo_jugador(T0, id="a", params=P), nombre="Los Paz", emblema=ANCLA))
    repo.agregar(nuevo_jugador(T0, id="b", params=P))
    with pytest.raises(AccionInvalida):
        with repo.bloquear("b") as lote:
            lote.guardar(replace(lote["b"], nombre="LOS PAZ"))
    with pytest.raises(AccionInvalida):
        with repo.bloquear("b") as lote:
            lote.guardar(replace(lote["b"], nombre="Otros", emblema=ANCLA))


def test_jugador_inexistente(repo):
    with pytest.raises(KeyError):
        with repo.bloquear("nadie"):
            pass
