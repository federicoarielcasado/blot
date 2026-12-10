import json
import random

from blot.reglas.banda import renovar_candidatos
from blot.reglas.parametros import cargar
from blot.servidor.serializacion import jugador_a_json, jugador_de_json
from blot.sim.simulacion import perfiles, simular

P = cargar()


def ida_y_vuelta(j):
    return jugador_de_json(json.loads(json.dumps(jugador_a_json(j))))


def test_un_jugador_a_mitad_de_temporada_vuelve_igual():
    # Una temporada corta deja de todo: negocios, banda, cola con dados, maestría,
    # inventario, libreta, equipo (claves enteras), historial...
    j = simular(perfiles(P)["casual"], dias=4, params=P).final
    j = renovar_candidatos(j, j.actualizado, random.Random(1), params=P)
    assert j.trabajos and j.secuaces and j.libreta is not None
    assert ida_y_vuelta(j) == j


def test_formato_versionado():
    j = simular(perfiles(P)["casual"], dias=1, params=P).final
    assert jugador_a_json(j)["_v"] == 1
