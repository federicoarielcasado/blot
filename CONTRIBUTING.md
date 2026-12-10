# Cómo colaborar en Blot

Guía para sumarse al desarrollo: preparar la PC, cómo trabajamos y las reglas del código. El juego en sí está en el [README](README.md) y el diseño completo, en [docs/diseno.md](docs/diseno.md): leé la parte que toca antes de programar una regla.

## Preparar la PC

Hace falta Python 3.11 o superior y git.

```
git clone https://github.com/federicoarielcasado/blot.git
cd blot
python -m venv .venv
.venv\Scripts\activate              # Windows (en Linux o Mac: source .venv/bin/activate)
pip install -e ".[dev,servidor]"
pytest
```

Si `pytest` pasa, está todo listo. Para ver el juego andando:

```
python -m blot.servidor invitar 1      # un código para entrar
python -m blot.servidor poblar 5       # unos rivales de la IA
python -m blot.servidor correr         # el juego en http://127.0.0.1:8000
```

Fuera del horario del juego (de 10 a 22, hora argentina) el servidor responde «cerrado»: para probar de noche, antes de `correr` poné `$env:BLOT_HORARIO = "0"` (PowerShell). La base de desarrollo (`blot.db`) queda en la carpeta del repo y git la ignora.

El panel de control (`python -m blot.control`) es para manejar el servidor de la prueba; para desarrollar no hace falta.

## Cómo trabajamos

- **Ramas y pull requests.** Nada va directo a `main`: cada cambio en una rama propia (`trabajos-cola`, `arreglo-lavadero`) y un pull request para revisarlo. Durante una prueba el servidor corre con el código de `main`, así que lo que entra ahí lo juegan los testers.
- **Un aspecto por vez.** Cambios chicos, de lo básico a lo complejo, en vez de un pull request que toca todo.
- **Commits chicos y descriptivos, en castellano**, con el área adelante: «Reglas: el depósito no se golpea», «Panel: abrir y cerrar el túnel».
- **`pytest` antes de cada commit.** Un commit con tests fallando no entra.
- **Las decisiones de diseño las toma Fede.** Si una regla no está definida en el diseño, se implementa con un valor razonable marcado `# provisorio` y se avisa en el pull request; si contradice el diseño, se pregunta antes.

## Reglas del código

- **`blot/reglas/` son funciones puras.** Reciben el estado, el momento (`ahora`) y, si hay azar, un `random.Random`; devuelven el estado nuevo. Nada lee el reloj ni usa el `random` global, y nada hace I/O: las mismas reglas las usan la simulación y el servidor, y así una partida se puede repetir con la misma semilla.
- **Ningún número en el código.** Todos salen de `datos/parametros.toml`. Los que el diseño no define llevan el comentario `# provisorio`.
- **Cada regla nueva lleva su test** en `tests/`.
- **El núcleo no tiene dependencias**: `blot/reglas/` y `blot/sim/` usan solo la biblioteca estándar. FastAPI, SQLAlchemy y compañía son solo del servidor.
- **El servidor manda.** El cliente pide acciones y nunca manda su estado; la hora la pone el servidor, y el azar se sortea ahí y no se le muestra al jugador.
- **La aplicación web no tiene paso de compilación**: HTML, CSS y módulos de JavaScript tal cual, servidos por el propio servidor. Se cambia un archivo y se recarga.

## Vocabulario del juego

- Nunca la palabra «Familia»: las organizaciones se llaman «Los Medina», «Los del Dique», etc.
- Efectivo **sucio** (se roba, se lava) y **limpio** (a salvo). Patrimonio = limpio + valor invertido + 0,5 × sucio.
- Negocios del MVP: depósito → punto de venta → lavadero, más cuartel y guardia.
- Los textos del juego van en castellano rioplatense.

## Dónde está cada cosa

| Carpeta | Qué hay |
| --- | --- |
| `blot/reglas/` | Las reglas del juego, puras |
| `blot/sim/` | La simulación de temporadas con perfiles de jugador (`python -m blot.sim`) |
| `blot/servidor/` | La API (FastAPI), la base, la IA que juega sola y la administración |
| `blot/control/` | El panel de control local |
| `blot/web/` | La aplicación web: `js/pantallas/` tiene una pantalla por pestaña |
| `datos/parametros.toml` | Todos los números del juego |
| `tests/` | Las pruebas |
| `docs/` | Diseño, resultados de la simulación, guía de la prueba y el arte |
| `herramientas/` | Prueba de carga y scripts del arte |

Lo que no está en el repo: `local/` (configuración y bases del panel de cada PC) y `salidas/` (resultados de la simulación, se regeneran). Las grillas originales del arte se guardan aparte; si vas a trabajar en el arte, pedíselas a Fede.
