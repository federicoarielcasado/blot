"""Corta una grilla de ilustraciones y empareja el tono de todas.

Uso:
    python ilustraciones.py grilla.png FILAS COLUMNAS nombre1,nombre2,... carpeta_salida [ANCHOxALTO]

Por cada celda genera <nombre>.png y <nombre>.webp en blanco y negro con contraste
normalizado, y una hoja de control (_control.png) con todas juntas.
Si se da ANCHOxALTO (por ejemplo 800x600), cada imagen se recorta al centro a esa proporción
y se escala a ese tamaño.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

BLANCO = 235        # brillo mínimo para considerar un píxel parte de un separador
LLENO = 0.85        # fracción de una línea que debe ser blanca para ser separador
BUSQUEDA = 0.08     # cuánto se aleja (fracción de la celda) el separador de su posición teórica
INSET = 0.03        # recorte extra hacia adentro para borrar restos del separador
PCT_BAJO, PCT_ALTO = 1, 99   # percentiles para estirar el contraste


def cortes(perfil: np.ndarray, n: int) -> list[int]:
    """Posiciones de corte a lo largo de un eje: separadores detectados o, si no hay, geométricos."""
    largo = len(perfil)
    paso = largo / n
    res = [0]
    for k in range(1, n):
        teorico = int(k * paso)
        a, b = max(0, int(teorico - BUSQUEDA * paso)), min(largo, int(teorico + BUSQUEDA * paso))
        blancos = np.nonzero(perfil[a:b] >= LLENO)[0]
        res.append(a + int(blancos.mean()) if len(blancos) else teorico)
    res.append(largo)
    return res


def quitar_bordes_claros(celda: Image.Image, margen: float = 40, maximo: float = 0.06) -> Image.Image:
    """Recorta filas y columnas de borde mucho más claras que el interior (restos de separadores)."""
    g = np.asarray(ImageOps.grayscale(celda), dtype=np.float32)
    h, w = g.shape
    ref = float(np.median(g))
    filas, cols = g.mean(axis=1), g.mean(axis=0)
    top, bot, izq, der = 0, h, 0, w
    while top < h * maximo and filas[top] > ref + margen:
        top += 1
    while h - bot < h * maximo and filas[bot - 1] > ref + margen:
        bot -= 1
    while izq < w * maximo and cols[izq] > ref + margen:
        izq += 1
    while w - der < w * maximo and cols[der - 1] > ref + margen:
        der -= 1
    return celda.crop((izq, top, der, bot))


def normalizar(celda: Image.Image) -> Image.Image:
    gris = np.asarray(ImageOps.grayscale(celda), dtype=np.float32)
    lo, hi = np.percentile(gris, [PCT_BAJO, PCT_ALTO])
    gris = np.clip((gris - lo) / max(hi - lo, 1) * 255, 0, 255)
    return Image.fromarray(gris.astype(np.uint8))


def ajustar(img: Image.Image, tam: tuple[int, int] | None) -> Image.Image:
    return ImageOps.fit(img, tam, Image.LANCZOS) if tam else img


def main():
    ruta, filas, cols = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    nombres, salida = sys.argv[4].split(","), Path(sys.argv[5])
    tam = tuple(int(v) for v in sys.argv[6].lower().split("x")) if len(sys.argv) > 6 else None
    if len(nombres) != filas * cols:
        sys.exit(f"Hay {len(nombres)} nombres para {filas * cols} celdas")
    salida.mkdir(parents=True, exist_ok=True)
    img = Image.open(ruta).convert("RGB")
    gris = np.asarray(ImageOps.grayscale(img))
    blanco = gris >= BLANCO
    ys = cortes(blanco.mean(axis=1), filas)
    xs = cortes(blanco.mean(axis=0), cols)
    hechas = []
    for i, nombre in enumerate(nombres):
        f, c = divmod(i, cols)
        y0, y1, x0, x1 = ys[f], ys[f + 1], xs[c], xs[c + 1]
        dy, dx = int((y1 - y0) * INSET), int((x1 - x0) * INSET)
        celda = img.crop((x0 + dx, y0 + dy, x1 - dx, y1 - dy))
        # Recortar bordes blancos que hayan quedado del separador
        g = np.asarray(ImageOps.grayscale(celda))
        filas_ok = np.nonzero((g < 170).mean(axis=1) > 0.2)[0]
        cols_ok = np.nonzero((g < 170).mean(axis=0) > 0.2)[0]
        if len(filas_ok) and len(cols_ok):
            celda = celda.crop((cols_ok[0], filas_ok[0], cols_ok[-1] + 1, filas_ok[-1] + 1))
        celda = quitar_bordes_claros(celda)
        final = ajustar(normalizar(celda), tam)
        final.save(salida / f"{nombre}.png")
        final.save(salida / f"{nombre}.webp", quality=85)
        hechas.append(final)
    # Hoja de control
    lado = 220
    hoja = Image.new("L", (lado * cols, lado * filas), 20)
    for i, im in enumerate(hechas):
        f, c = divmod(i, cols)
        mini = ImageOps.contain(im, (lado - 10, lado - 10))
        hoja.paste(mini, (c * lado + (lado - mini.width) // 2, f * lado + (lado - mini.height) // 2))
    hoja.save(salida / "_control.png")
    print(f"{len(nombres)} ilustraciones en {salida} (cortes y={ys} x={xs})")


if __name__ == "__main__":
    main()
