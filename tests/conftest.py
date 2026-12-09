from dataclasses import fields, is_dataclass

import pytest


def iguales(a, b, ruta="estado"):
    """Compara estados en profundidad: floats con tolerancia, el resto exacto."""
    if is_dataclass(a):
        assert type(a) is type(b), ruta
        for f in fields(a):
            iguales(getattr(a, f.name), getattr(b, f.name), f"{ruta}.{f.name}")
    elif isinstance(a, (tuple, list)):
        assert len(a) == len(b), ruta
        for k, (x, y) in enumerate(zip(a, b)):
            iguales(x, y, f"{ruta}[{k}]")
    elif isinstance(a, dict):
        assert a.keys() == b.keys(), ruta
        for k in a:
            iguales(a[k], b[k], f"{ruta}[{k!r}]")
    elif isinstance(a, float):
        assert a == pytest.approx(b, abs=1e-6), ruta
    else:
        assert a == b, ruta
