"""Con varios pedidos a la vez, nadie pisa lo que guardó otro."""

import threading
from dataclasses import replace
from datetime import datetime, timezone

from blot.reglas.estado import nuevo_jugador
from blot.servidor.repositorio import Repositorio

T0 = datetime(2026, 12, 1, 13, tzinfo=timezone.utc)


def test_bloquear_no_pierde_cambios_con_hilos(tmp_path):
    repo = Repositorio(f"sqlite:///{tmp_path / 'blot.db'}")
    repo.crear_tablas()
    for i in ("a", "b"):
        repo.agregar(replace(nuevo_jugador(T0, id=i), sucio=10_000))

    def restar(ids, veces):
        for _ in range(veces):
            with repo.bloquear(*ids) as lote:
                for i in ids:
                    lote.guardar(replace(lote[i], sucio=lote[i].sucio - 1))

    # Unos tocan a uno solo; otros, a los dos a la vez (como una pelea o la IA).
    hilos = [threading.Thread(target=restar, args=(ids, 25)) for ids in (["a"], ["b"], ["a", "b"], ["a"], ["a", "b"])]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert repo.leer("a").sucio == 10_000 - 25 * 4
    assert repo.leer("b").sucio == 10_000 - 25 * 3
