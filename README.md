# Blot

*Ink doesn't wash out.*

<p align="center">
  <img src="docs/arte/ilus/escenas/escena_puerto.webp" alt="El puerto de noche" width="100%">
</p>

MMO de estrategia criminal por texto, asincrónico, con temporadas, wipes y rankings. Reinterpreta Mafia Wars (Zynga) con decisiones de riesgo y beneficio en lugar de clicks.

Cada jugador arranca solo en el puerto, con una organización propia («Los Medina», «Los del Dique») y una temporada de 14 días para llegar arriba en el ranking.

## El negocio

La plata entra **sucia**: se roba y hay que lavarla. La **limpia** queda a salvo. La cadena del MVP es depósito → punto de venta → lavadero, más el cuartel, donde vive la banda. Cada negocio puede tener un guardia.

<p align="center">
  <img src="docs/arte/ilus/instalaciones/deposito.webp" alt="Depósito" width="24%">
  <img src="docs/arte/ilus/instalaciones/punto_venta.webp" alt="Punto de venta" width="24%">
  <img src="docs/arte/ilus/instalaciones/lavadero.webp" alt="Lavadero" width="24%">
  <img src="docs/arte/ilus/instalaciones/cuartel.webp" alt="Cuartel" width="24%">
</p>

## Los trabajos

Los trabajos del puerto gastan energía y dan sucio, respeto y experiencia. Se encolan para que corran mientras el jugador no está. A veces aparece un imprevisto (un patrullero, un sereno, un testigo) y hay que decidir qué hacer.

<p align="center">
  <img src="docs/arte/ilus/trabajos/robar_muelle.webp" alt="Robar en el muelle" width="24%">
  <img src="docs/arte/ilus/trabajos/asaltar_camion.webp" alt="Asaltar un camión" width="24%">
  <img src="docs/arte/ilus/trabajos/cobrar_deuda.webp" alt="Cobrar una deuda" width="24%">
  <img src="docs/arte/ilus/trabajos/traslado_nocturno.webp" alt="Traslado nocturno" width="24%">
</p>

<p align="center">
  <img src="docs/arte/ilus/imprevistos/imprevisto_patrullero.webp" alt="Imprevisto: patrullero" width="32%">
  <img src="docs/arte/ilus/imprevistos/imprevisto_sereno.webp" alt="Imprevisto: sereno" width="32%">
  <img src="docs/arte/ilus/imprevistos/imprevisto_testigo.webp" alt="Imprevisto: testigo" width="32%">
</p>

## Las peleas

Se puede atacar a otro jugador o dar un golpe a uno de sus negocios. La pelea es por rondas, con objetos (vendas, adrenalina, bombas de humo) y una defensa programada que actúa cuando el dueño no está conectado.

<p align="center">
  <img src="docs/arte/ilus/pelea/pelea_entrada_sigilo.webp" alt="Entrada con sigilo" width="32%">
  <img src="docs/arte/ilus/pelea/pelea_choque.webp" alt="El choque" width="32%">
  <img src="docs/arte/ilus/pelea2/defensa_guardia.webp" alt="El guardia defiende" width="32%">
</p>

## La banda

Los secuaces suman poder y se reclutan entre los candidatos del día. Unos 20 rivales de la IA, marcados como tales, completan el puerto.

<p align="center">
  <img src="docs/arte/ilus/retratos_jugador/jugador_01.webp" alt="Retrato de jugador" width="15%">
  <img src="docs/arte/ilus/retratos_jugador/jugador_04.webp" alt="Retrato de jugador" width="15%">
  <img src="docs/arte/ilus/retratos_lideres/lider_03.webp" alt="Retrato de líder" width="15%">
  <img src="docs/arte/ilus/retratos_lideres/lider_06.webp" alt="Retrato de líder" width="15%">
  <img src="docs/arte/ilus/retratos_secuaces/secuaz_02.webp" alt="Retrato de secuaz" width="15%">
  <img src="docs/arte/ilus/retratos_secuaces/secuaz_07.webp" alt="Retrato de secuaz" width="15%">
</p>

## El mercado

Armas en cuatro líneas, herramientas para los trabajos difíciles y objetos para las peleas. Se compran con sucio y se revenden a la mitad.

<p align="center">
  <img src="docs/arte/ilus/armas/navaja.webp" alt="Navaja" width="15%">
  <img src="docs/arte/ilus/armas/pistola_silenciada.webp" alt="Pistola silenciada" width="15%">
  <img src="docs/arte/ilus/armas/escopeta_recortada.webp" alt="Escopeta recortada" width="15%">
  <img src="docs/arte/ilus/armas/subfusil.webp" alt="Subfusil" width="15%">
  <img src="docs/arte/ilus/herramientas/taladro.webp" alt="Taladro" width="15%">
  <img src="docs/arte/ilus/objetos/venda.webp" alt="Venda" width="15%">
</p>

## Íconos

<p align="center">
  <img src="docs/arte/hojas/tira.svg" alt="Íconos de Blot" width="100%">
</p>

Los 57 íconos están en [docs/arte/hojas/todos.svg](docs/arte/hojas/todos.svg). Las hojas se regeneran con `python herramientas/arte/hojas_iconos.py`.

## Estado

**Fase 1 — MVP.** La fase 0 está cerrada: la simulación de una temporada completa, con perfiles de jugador (casual, intensivo, una entrada por día e IA), cumple las condiciones de salida con y sin PvP ([docs/simulacion.md](docs/simulacion.md)). El servidor, la IA, el panel de control y la versión de escritorio de la aplicación web están hechos; lo próximo es la prueba interna ([docs/prueba.md](docs/prueba.md)), después la prueba de 14 días y la versión para celular.

| Fase | Qué es | Estado |
|---|---|---|
| 0 | Módulo de reglas + simulación de temporada | Cerrada |
| 1 | MVP: servidor FastAPI y aplicación web, prueba de 14 días | En curso |
| 2–5 | Profundidad económica, clanes, temporada completa, expansiones | Futuro |

## Estructura

```
blot/
├── blot/
│   ├── reglas/      Reglas del juego, puras y sin estado global. Las usan la simulación y el servidor.
│   ├── sim/         Simulación de temporada con perfiles de jugador.
│   ├── servidor/    API FastAPI: estado en la base, invitaciones, acciones e IA.
│   ├── control/     Panel de control local para manejar y seguir el servidor.
│   └── web/         Aplicación web del jugador (HTML, CSS y JavaScript, sin compilar).
├── datos/           parametros.toml: todos los números del juego.
├── tests/           Pruebas con pytest.
├── docs/
│   ├── diseno.md    Documento de diseño.
│   ├── simulacion.md  Resultados de la simulación y calibración.
│   ├── prueba.md    Paso a paso para preparar y seguir una prueba.
│   ├── arte/        Íconos (SVG), ilustraciones (WebP) y hojas para mostrar.
│   └── maqueta/     Capturas de las pantallas maquetadas.
└── herramientas/    Prueba de carga.
    └── arte/        Scripts del pipeline de arte (recorte de grillas, vectorizado, color, hojas).
```

## Cómo correrlo

Requiere Python 3.11 o superior.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e .[dev]
pytest
python -m blot.sim              # una temporada por perfil y las condiciones de salida
python -m blot.sim --pvp        # el mundo compartido, con peleas entre jugadores
```

El servidor usa SQLite, que alcanza para la prueba (ver la prueba de carga más abajo); acepta también PostgreSQL:

```
pip install -e .[dev,servidor]
python -m blot.servidor invitar 3      # códigos de invitación
python -m blot.servidor poblar 20      # los rivales de la IA
python -m blot.servidor correr         # API en http://127.0.0.1:8000 (documentación en /docs); la IA juega sola
```

Con el servidor andando, el juego se abre en http://127.0.0.1:8000: se entra con el código de invitación, que sirve también para entrar desde otro dispositivo. Está la versión de escritorio con las 8 pestañas (Inicio, Trabajos, Combate, Negocios, Banda, Mercado, Inventario y Ranking) y la pantalla de cierre de temporada; la de celular viene después.

Para manejarlo desde la PC hay un panel de control local:

```
python -m blot.control                 # abre http://127.0.0.1:8100
```

Desde ahí se enciende y se apaga el servidor (corre aparte: cerrar el panel no corta la prueba), se cambia la configuración, se crean invitaciones y rivales, se pone en mantenimiento, se pausa la IA y se respalda. Muestra las métricas por ruta, la actividad en vivo, el registro y la ficha de cada jugador con su historial: qué compró, qué encoló, qué intentó y no pudo. Los eventos se exportan en CSV para calibrar la IA y el juego. En «Testers» están los reportes del botón «Reportar» (con la pantalla y el estado del jugador), las encuestas del cierre y el aviso de problemas conocidos que ven todos al entrar. La configuración, la base de desarrollo y los respaldos quedan en `local/`, fuera de git.

Para que los testers entren desde afuera, el panel abre un túnel de Cloudflare: publica el servidor en una dirección `https://….trycloudflare.com`, sin abrir puertos del router ni tener una cuenta. La dirección cambia cada vez que se abre el túnel. Hace falta instalar `cloudflared` una vez:

```
winget install --id Cloudflare.cloudflared
```

El paso a paso para preparar y seguir una prueba está en [docs/prueba.md](docs/prueba.md).

Para medir cuánto aguanta el servidor, `python herramientas/carga.py --jugadores 35 --minutos 2` levanta una copia en una base temporal y la hace jugar sin pausa.

## Principios del código

Para sumarse al desarrollo, ver [CONTRIBUTING.md](CONTRIBUTING.md).

- **Las reglas son funciones puras**: reciben el estado y el momento (`ahora`) y devuelven el estado nuevo. Nada lee el reloj por su cuenta, así la simulación puede adelantar el tiempo y el servidor calcula la producción aunque haya estado cerrado.
- **Ningún número vive en el código**: todo sale de `datos/parametros.toml`.
- **El azar se inyecta**: cada función que tira dados recibe un `random.Random`, así una simulación se puede repetir con la misma semilla.

## Arte

Ilustraciones en blanco y negro, estilo noir. Tipografías: Bebas Neue, Barlow y Special Elite (Google Fonts). Acento: `#4FB3BF`.

Todos los derechos reservados.
