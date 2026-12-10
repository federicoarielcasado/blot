"""Desde qué plataforma juega cada uno: para el panel y para analizar la prueba.

La app manda la cabecera X-Blot-Plataforma con el tipo de pantalla que detecta
(escritorio o celular). El sistema operativo sale del navegador (User-Agent).
Si la cabecera falta o trae otra cosa, el tipo también se deduce del navegador.
Más adelante, las versiones para Google Play y Steam mandan su propio tipo.
"""

from __future__ import annotations

TIPOS = ("escritorio", "celular", "tableta")

_SISTEMAS = (  # en orden: Android dice «Linux» y el iPad a veces dice «Macintosh»
    ("Android", "Android"),
    ("iPhone", "iOS"),
    ("iPad", "iOS"),
    ("Windows", "Windows"),
    ("Mac OS X", "macOS"),
    ("CrOS", "ChromeOS"),
    ("Linux", "Linux"),
)


def detectar(cabecera: str | None, navegador: str | None) -> dict[str, str]:
    navegador = navegador or ""
    sistema = next((s for clave, s in _SISTEMAS if clave in navegador), "otro")
    tipo = (cabecera or "").strip().lower()
    if tipo not in TIPOS:
        if "iPad" in navegador or ("Android" in navegador and "Mobile" not in navegador):
            tipo = "tableta"
        elif "Mobi" in navegador or sistema in ("Android", "iOS"):
            tipo = "celular"
        else:
            tipo = "escritorio"
    return {"tipo": tipo, "sistema": sistema}
