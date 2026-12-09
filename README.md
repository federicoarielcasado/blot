# Blot

*Ink doesn't wash out.*

MMO de estrategia criminal por texto, asincrónico, con temporadas, wipes y rankings. Reinterpreta Mafia Wars (Zynga) con decisiones de riesgo y beneficio en lugar de clicks.

## Estado

**Fase 0 — Simulación.** Se programa el módulo de reglas en Python y se simula una temporada completa con perfiles de jugador (casual, intensivo, IA) para calibrar la economía antes de escribir el servidor.

| Fase | Qué es | Estado |
|---|---|---|
| 0 | Módulo de reglas + simulación de temporada | En curso |
| 1 | MVP: servidor FastAPI + PostgreSQL y aplicación web, prueba de 14 días | Pendiente |
| 2–5 | Profundidad económica, clanes, temporada completa, expansiones | Futuro |

## Estructura

```
blot/
├── blot/
│   ├── reglas/      Reglas del juego, puras y sin estado global. Las usan la simulación y el servidor.
│   └── sim/         Simulación de temporada con perfiles de jugador.
├── datos/           parametros.toml: todos los números del juego (placeholders hasta calibrar).
├── tests/           Pruebas con pytest.
├── docs/
│   ├── diseno.md    Copia del documento de diseño (el original vivo está aparte).
│   ├── arte/        Íconos (SVG) e ilustraciones (WebP) del MVP.
│   └── maqueta/     Capturas de las pantallas maquetadas.
└── herramientas/
    └── arte/        Scripts del pipeline de arte (recorte de grillas, vectorizado, color).
```

## Cómo correrlo

Requiere Python 3.11 o superior.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e .[dev]
pytest
```

## Principios del código

- **Las reglas son funciones puras**: reciben el estado y el momento (`ahora`) y devuelven el estado nuevo. Nada lee el reloj por su cuenta, así la simulación puede adelantar el tiempo y el servidor calcula la producción aunque haya estado cerrado.
- **Ningún número vive en el código**: todo sale de `datos/parametros.toml`.
- **El azar se inyecta**: cada función que tira dados recibe un `random.Random`, así una simulación se puede repetir con la misma semilla.

## Arte

Tipografías: Bebas Neue, Barlow y Special Elite (Google Fonts). Acento: `#4FB3BF`.

Todos los derechos reservados.
