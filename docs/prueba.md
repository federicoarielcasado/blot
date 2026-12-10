# Guía de la prueba

Paso a paso para la prueba interna y, después, la de 14 días con testers. Todo se maneja desde el panel (`python -m blot.control`, en http://127.0.0.1:8100).

## Una sola vez

1. Instalar `cloudflared` para el túnel:
   ```
   winget install --id Cloudflare.cloudflared
   ```
2. Revisar que la PC no se suspenda mientras dura la prueba (Configuración de Windows → Energía → «Suspender»: nunca, enchufada). El servidor corre en esta PC: si se duerme, el juego se corta para todos.

## Antes de cada prueba

1. **Base nueva.** En Configuración, cambiar «Base» por un archivo propio de esa prueba, por ejemplo `local/interna.db` y después `local/temporada1.db`. Así la prueba interna no se mezcla con la de los testers, y cada una queda guardada aparte.
2. **Inicio de la temporada.** Fijarlo en la apertura del día 1 (por ejemplo, un lunes a las 10:00). El cierre queda 14 días después, a las 22:00.
3. **Horario.** Dejar tildado «Respetar el horario» (de 10 a 22). Para la prueba interna se puede destildar, si se juega de noche.
4. **Rivales de la IA.** Crear 20 desde Configuración.
5. **Invitaciones.** Crear un código por persona y anotarlas: cada código es la entrada de esa persona, también desde otro dispositivo.
6. **Aviso de problemas conocidos.** En «Testers», escribir lo que ya se sabe que falla o falta (por ejemplo, «la versión para celular todavía no está»).
7. **Encender el servidor** y **abrir el túnel**. Copiar la dirección `https://….trycloudflare.com` con un clic y pasarla junto con cada código.

La dirección del túnel cambia cada vez que se abre: dejarlo abierto durante toda la prueba. Si se cae, hay que avisar la dirección nueva.

## Durante la prueba

- **Testers:** los reportes llegan con la pantalla y el estado del jugador. Conviene mirarlos una vez por día.
- **Métricas:** rechazos y errores por ruta. Un error del servidor (500) siempre es nuestro; un rechazo (409) puede ser un jugador que intenta algo antes de tiempo, o una pantalla que no explica bien.
- **Jugadores:** la ficha de cada uno muestra en qué paso de la bienvenida quedó, su historial y lo que intentó sin poder. Si muchos abandonan en el mismo paso, ahí hay algo para mejorar.
- **Respaldo:** se hace uno por día solo, en `local/respaldos`. Antes de un cambio grande, conviene hacer uno a mano desde el panel.
- **Arreglos a mitad de prueba:** se puede apagar el servidor, actualizar el código y volver a encenderlo; nadie pierde nada, porque todo queda en la base. Mejor hacerlo fuera del horario (de 22 a 10).

## Al cierre

1. Los rankings se congelan solos el día 14 a las 22:00, y la app muestra la pantalla de cierre con la encuesta.
2. Dejar el servidor encendido un par de días más, para que todos lleguen a ver el cierre y responder la encuesta.
3. Exportar la actividad en CSV (pestaña Actividad) y guardar la base de esa temporada.

## Prueba interna

Antes de los testers, unos días jugando nosotros con la misma configuración. Lo que conviene probar a propósito:

- la bienvenida completa, desde un navegador sin datos guardados;
- entrar con el mismo código desde otra computadora;
- una pelea de verdad entre dos personas, con un ataque abandonado a la mitad;
- apagar y encender el servidor con trabajos en la cola;
- el botón «Reportar» y el aviso;
- el cierre, adelantando el inicio de la temporada en una base aparte.
