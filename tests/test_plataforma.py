"""Desde qué plataforma juega cada uno."""

from blot.servidor.plataforma import detectar

CHROME_WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
ANDROID = "Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"
TABLETA_ANDROID = "Mozilla/5.0 (Linux; Android 13; SM-X200) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"


def test_lo_que_manda_la_app_manda():
    assert detectar("celular", CHROME_WINDOWS) == {"tipo": "celular", "sistema": "Windows"}
    assert detectar("ESCRITORIO", ANDROID)["tipo"] == "escritorio"


def test_sin_cabecera_se_deduce_del_navegador():
    assert detectar(None, CHROME_WINDOWS) == {"tipo": "escritorio", "sistema": "Windows"}
    assert detectar(None, ANDROID) == {"tipo": "celular", "sistema": "Android"}
    assert detectar("otra cosa", IPHONE) == {"tipo": "celular", "sistema": "iOS"}
    assert detectar(None, TABLETA_ANDROID)["tipo"] == "tableta"
    assert detectar(None, None) == {"tipo": "escritorio", "sistema": "otro"}
