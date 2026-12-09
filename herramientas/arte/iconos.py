"""Corta una grilla de íconos, la limpia y la vectoriza.

Uso:
    python iconos.py grilla.png FILAS COLUMNAS nombre1,nombre2,... carpeta_salida

Por cada celda genera:
    <nombre>.svg  vector (relleno currentColor, se colorea desde CSS)
    <nombre>.png  512x512, silueta blanca sobre transparente
Y una hoja de control (_control.png) con cada ícono a 24, 48 y 96 px.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import potrace
from PIL import Image

INSET = 0.05        # recorte hacia adentro de cada celda (quita las líneas de la grilla)
MIN_AREA = 0.0008   # manchas más chicas que esta fracción de la celda se borran
SIZE = 512          # tamaño final de cada ícono
PAD = 0.08          # margen alrededor de la silueta en el ícono final


def limpiar(celda: np.ndarray) -> np.ndarray:
    """Devuelve una máscara booleana (True = silueta) recortada y centrada en un cuadrado."""
    gris = cv2.cvtColor(celda, cv2.COLOR_RGB2GRAY)
    _, bn = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Borrar manchas sueltas
    n, etiquetas, stats, _ = cv2.connectedComponentsWithStats(bn, connectivity=8)
    minimo = MIN_AREA * bn.size
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < minimo:
            bn[etiquetas == i] = 0
    ys, xs = np.nonzero(bn)
    if len(xs) == 0:
        raise ValueError("celda vacía")
    bn = bn[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    # Centrar en un cuadrado con margen
    lado = int(max(bn.shape) * (1 + 2 * PAD))
    lienzo = np.zeros((lado, lado), np.uint8)
    y0 = (lado - bn.shape[0]) // 2
    x0 = (lado - bn.shape[1]) // 2
    lienzo[y0:y0 + bn.shape[0], x0:x0 + bn.shape[1]] = bn
    lienzo = cv2.resize(lienzo, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    return lienzo > 127


def a_svg(mascara: np.ndarray) -> str:
    """Vectoriza la máscara con potrace y devuelve un SVG con curvas Bézier."""
    trazo = potrace.Bitmap(~mascara).trace(turdsize=4, alphamax=1.0, opticurve=True, opttolerance=0.2)
    partes = []
    for curva in trazo:
        x, y = curva.start_point.x, curva.start_point.y
        d = [f"M{x:.1f} {y:.1f}"]
        for seg in curva.segments:
            if seg.is_corner:
                d.append(f"L{seg.c.x:.1f} {seg.c.y:.1f}L{seg.end_point.x:.1f} {seg.end_point.y:.1f}")
            else:
                d.append(f"C{seg.c1.x:.1f} {seg.c1.y:.1f} {seg.c2.x:.1f} {seg.c2.y:.1f} "
                         f"{seg.end_point.x:.1f} {seg.end_point.y:.1f}")
        partes.append("".join(d) + "Z")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}">'
            f'<path fill="currentColor" fill-rule="evenodd" d="{"".join(partes)}"/></svg>\n')


def main():
    ruta, filas, cols, nombres, salida = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4].split(","), Path(sys.argv[5])
    if len(nombres) != filas * cols:
        sys.exit(f"Hay {len(nombres)} nombres para {filas * cols} celdas")
    salida.mkdir(parents=True, exist_ok=True)
    img = np.array(Image.open(ruta).convert("RGB"))
    alto, ancho = img.shape[:2]
    ch, cw = alto / filas, ancho / cols
    control = []
    for i, nombre in enumerate(nombres):
        f, c = divmod(i, cols)
        y0, y1 = int((f + INSET) * ch), int((f + 1 - INSET) * ch)
        x0, x1 = int((c + INSET) * cw), int((c + 1 - INSET) * cw)
        mascara = limpiar(img[y0:y1, x0:x1])
        (salida / f"{nombre}.svg").write_text(a_svg(mascara), encoding="utf-8")
        rgba = np.zeros((SIZE, SIZE, 4), np.uint8)
        rgba[mascara] = (255, 255, 255, 255)
        png = Image.fromarray(rgba)
        png.save(salida / f"{nombre}.png")
        control.append(png)
    # Hoja de control: cada ícono a 24, 48 y 96 px sobre fondo oscuro
    tamanos, celda = (24, 48, 96), 110
    hoja = Image.new("RGBA", (celda * len(tamanos), celda * len(control)), (14, 14, 16, 255))
    for i, png in enumerate(control):
        for j, t in enumerate(tamanos):
            chico = png.resize((t, t), Image.LANCZOS)
            hoja.alpha_composite(chico, (j * celda + (celda - t) // 2, i * celda + (celda - t) // 2))
    hoja.save(salida / "_control.png")
    print(f"{len(nombres)} íconos en {salida}")


if __name__ == "__main__":
    main()
