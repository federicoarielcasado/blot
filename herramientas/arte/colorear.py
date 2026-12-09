"""Agrega color a una ilustración en blanco y negro sin redibujarla.

Uso:
    python colorear.py entrada.png salida.png MODO [color_hex]

Modos:
    duotono   mapa de degradado: negro -> color de la ciudad -> hueso
    luces     mantiene el blanco y negro y tiñe solo las zonas más claras (lámparas, reflejos)
"""
import sys
import numpy as np
from PIL import Image

HUESO = np.array([237, 234, 228], np.float32)
NEGRO = np.array([10, 10, 12], np.float32)


def hex_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def duotono(g: np.ndarray, color: np.ndarray) -> np.ndarray:
    t = g[..., None] / 255.0
    medio = 0.55
    bajo = NEGRO + (color - NEGRO) * np.clip(t / medio, 0, 1)
    alto = color + (HUESO - color) * np.clip((t - medio) / (1 - medio), 0, 1)
    return np.where(t < medio, bajo, alto)


def luces(g: np.ndarray, color: np.ndarray, umbral: float = 200) -> np.ndarray:
    base = np.repeat(g[..., None], 3, axis=2).astype(np.float32)
    peso = np.clip((g - umbral) / (255 - umbral), 0, 1)[..., None] * 0.75
    return base * (1 - peso) + (color * 0.6 + base * 0.4) * peso


def main():
    entrada, salida, modo = sys.argv[1], sys.argv[2], sys.argv[3]
    color = hex_rgb(sys.argv[4]) if len(sys.argv) > 4 else hex_rgb("#4FB3BF")
    g = np.asarray(Image.open(entrada).convert("L"), np.float32)
    rgb = duotono(g, color) if modo == "duotono" else luces(g, color)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(salida)


if __name__ == "__main__":
    main()
