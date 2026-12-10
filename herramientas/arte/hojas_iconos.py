"""Arma hojas de íconos para mostrar en el README de GitHub.

Los íconos están dibujados en `currentColor`: dentro de una imagen de GitHub
salen negros y en modo oscuro no se ven. Estas hojas los pintan con el acento
sobre fondo oscuro, así se leen en los dos temas.

Uso (desde la raíz del repo):
    python herramientas/arte/hojas_iconos.py

Genera docs/arte/hojas/tira.svg (una fila con los íconos principales) y
docs/arte/hojas/todos.svg (todos, con su nombre).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
ARTE = RAIZ / "docs" / "arte"
SALIDA = ARTE / "hojas"

ACENTO = "#4FB3BF"
FONDO = "#121316"
HUESO = "#EDEAE4"
LETRA = "Barlow, 'Segoe UI', Arial, sans-serif"

TIRA = [
    "sucio", "limpio", "lavado", "negocios", "produccion", "trabajos",
    "banda", "combate", "energia", "salud", "nivel", "ranking",
]

SVG = "{http://www.w3.org/2000/svg}"

# Los archivos no llevan tildes; las etiquetas sí.
TILDES = {
    "produccion": "producción", "duracion": "duración", "medico": "médico",
    "maestria": "maestría", "poderio": "poderío", "produccion hora": "producción por hora",
    "requiere herramienta": "pide herramienta", "nivel negocio": "nivel del negocio",
}


def iconos() -> dict[str, tuple[str, str]]:
    """nombre → (d, fill-rule) de cada ícono, sin metadatos."""
    salida = {}
    for archivo in sorted(ARTE.glob("grilla*/*.svg")):
        camino = ET.parse(archivo).getroot().find(f"{SVG}path")
        salida[archivo.stem] = (camino.get("d"), camino.get("fill-rule", "nonzero"))
    return salida


def _icono(d: str, regla: str, x: float, y: float, lado: float) -> str:
    escala = lado / 512
    return (f'<path transform="translate({x:.1f} {y:.1f}) scale({escala:.4f})" '
            f'fill="{ACENTO}" fill-rule="{regla}" d="{d}"/>')


def tira(todos: dict[str, tuple[str, str]]) -> str:
    lado, margen, paso = 56, 24, 80
    ancho = margen * 2 + paso * (len(TIRA) - 1) + lado
    alto = margen * 2 + lado
    partes = [f'<rect width="{ancho}" height="{alto}" rx="14" fill="{FONDO}"/>']
    for i, nombre in enumerate(TIRA):
        d, regla = todos[nombre]
        partes.append(_icono(d, regla, margen + i * paso, margen, lado))
    return _documento(ancho, alto, partes)


def hoja(todos: dict[str, tuple[str, str]], columnas: int = 10) -> str:
    lado, celda_x, celda_y, margen = 48, 96, 92, 24
    filas = -(-len(todos) // columnas)
    ancho = margen * 2 + celda_x * columnas
    alto = margen * 2 + celda_y * filas
    partes = [f'<rect width="{ancho}" height="{alto}" rx="14" fill="{FONDO}"/>']
    for i, (nombre, (d, regla)) in enumerate(todos.items()):
        cx = margen + (i % columnas) * celda_x + celda_x / 2
        y = margen + (i // columnas) * celda_y
        partes.append(_icono(d, regla, cx - lado / 2, y + 4, lado))
        etiqueta = nombre.replace("_", " ")
        etiqueta = TILDES.get(etiqueta, etiqueta)
        partes.append(f'<text x="{cx:.1f}" y="{y + lado + 24}" fill="{HUESO}" font-size="11" '
                      f'font-family="{LETRA}" text-anchor="middle">{etiqueta}</text>')
    return _documento(ancho, alto, partes)


def _documento(ancho: float, alto: float, partes: list[str]) -> str:
    cuerpo = "\n".join(partes)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" '
            f'width="{ancho}" height="{alto}">\n{cuerpo}\n</svg>\n')


def main() -> None:
    todos = iconos()
    SALIDA.mkdir(exist_ok=True)
    (SALIDA / "tira.svg").write_text(tira(todos), encoding="utf-8")
    (SALIDA / "todos.svg").write_text(hoja(todos), encoding="utf-8")
    print(f"{len(todos)} íconos en {SALIDA}")


if __name__ == "__main__":
    main()
