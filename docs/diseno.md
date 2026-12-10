# Blot — Documento de diseño

Dec 6, 2026 · @Federico Casado

## Visión y pilares

El juego es un MMO de estrategia asincrónico, basado en texto y de temática criminal actual. Cada jugador arranca como un don nadie y construye un imperio criminal compitiendo en rankings por temporadas. Reinterpreta Mafia Wars (Zynga, 2009–2016) reemplazando los clicks por decisiones de riesgo y beneficio.

**Pilares**

- **Riesgo y beneficio en cada decisión**, con probabilidades visibles antes de actuar.
- **Cada jugador encuentra su forma de jugar**: ciudad de inicio, origen y lo que decide construir.
- **Competencia justa**: temporadas con wipe y límites que igualan al jugador casual con el intensivo.
- **Mundo vivo**: organizaciones de la IA, clanes de jugadores y policía que reaccionan aunque no estés conectado.

**Referencias**

- Mafia Wars: temática, progresión por trabajos y maestría, ataques asincrónicos.
- Torn: MMO de texto activo desde 2004, con economía y crimen como ejes.

**Lo que se descarta del original**: temporizadores pensados para cobrar, el tamaño de la mafia atado a la cantidad de amigos, el equipo elegido automáticamente y los resultados previsibles.

## Modelo de juego y plataforma

El multiplayer asincrónico es el centro del juego, y la motivación principal es el ranking: un número alto y reconocimiento.

- **Servidor autoritativo**: todo cálculo que afecte un ranking (ganancias, ataques, mejoras) se resuelve en el servidor.
- **Singleplayer solo como tutorial**: el jugador aprende a cobrar, invertir y atacar, y termina eligiendo ciudad y origen.
- **Plataformas**: PC y Android, como aplicaciones. La primera prueba se juega en el navegador, con la misma aplicación web que después se empaqueta para cada plataforma.
- **Tecnología**: servidor en Python (FastAPI y PostgreSQL) y aplicación web responsive, que más adelante se envuelve para Google Play y Steam. Si un futuro tablero de combate lo pide, se reevalúa.

**Sesión típica (juego completo)**

1. Cobrar lo que produjeron los negocios mientras no estabas.
2. Decidir qué vender, qué lavar y qué guardar en cripto.
3. Invertir en negocios, cuartel o armas.
4. Gastar las acciones en encargos, golpes o ataques.
5. Controlar la notoriedad con sobornos o bajando el perfil.
6. Salir mientras los negocios siguen produciendo.

**Sesión típica en el MVP**: cobrar los negocios, vender y lavar; mejorar negocios o comprar en el Mercado; encolar trabajos y responder los imprevistos; atacar o dar golpes; ajustar la defensa programada.

## Temporadas y wipes

Cada temporada dura 2 meses por defecto, es un parámetro ajustable a 1 o 3 meses y termina con un wipe total del poder. Las fases se definen como porcentaje de la duración, y la velocidad de la economía se escala para que un negocio rinda en la misma proporción de la temporada.

- **Se borra**: plata, negocios, equipo, territorio y nivel.
- **Sobrevive (legado)**: logros, cosméticos y el historial de campeones. El poder nunca sobrevive.
- **Justificación narrativa**: un gran operativo federal desarma el bajo mundo, y las organizaciones destacadas quedan como leyendas.
- **Reglas por temporada**: cada una puede cambiar algo del mundo, por ejemplo cripto en caída, frontera cerrada o puerto militarizado.

**La temporada termina en La Guerra y un wipe total.** Porcentaje de la duración; días para una temporada de 2 meses.

| Fase | Duración | Qué pasa |
| --- | --- | --- |
| Arranque | 15% · ~9 días | Novatos protegidos, primeros negocios, encargos como guía |
| Expansión | 50% · ~30 días | PvP individual, clanes y barrios, guerras rankeadas |
| Tensión | 10% · ~6 días | Se cierran alianzas, acumular recursos |
| La Guerra | 25% · ~15 días | Guerras de clanes en mapa por turnos; define al campeón |
| Wipe | — | Operativo federal: se borra todo menos el legado |

La Guerra ocupa el último cuarto de la temporada, y el wipe borra todo menos el legado.

## Mundo: ciudades y orígenes

No hay premisa narrativa: todos los jugadores son don nadies que quieren llegar a lo más alto del crimen. Al empezar se eligen dos cosas con funciones distintas: la **ciudad** define dónde y en qué mercado operás, y el **origen** define quién sos y cómo operás.

### Ciudades

Son ficticias, pero cada una tiene un perfil claro para que el jugador sienta que eligió su estilo. Más adelante cada jugador puede expandirse a otras ciudades.

| Tipo de ciudad | Ventaja inicial | Negocios fuertes | Punto débil |
| --- | --- | --- | --- |
| Puerto | Contrabando más barato | Importación, desarmaderos, tráfico de mercadería | Mucha vigilancia aduanera |
| Frontera | Rutas de tráfico propias | Narcotráfico, armas | Rivales más violentos |
| Capital | Sobornos más baratos | Corrupción, lavado, finanzas | Negocios callejeros pobres |
| Industrial / interior | Energía y espacio baratos | Laboratorios, granjas de minería, químicos | Lejos de los mercados grandes |
| Turística | Mucha plata circulando | Casinos, prostitución, extorsión | Exposición mediática alta |

### Orígenes

Cada origen da tres cosas: **equipo inicial**, una **ventaja temprana** que se diluye a medida que avanzás, y un **rasgo permanente** chico. Con 5 ciudades y 6 orígenes hay 30 combinaciones.

| Origen | Equipo inicial | Ventaja temprana | Rasgo permanente |
| --- | --- | --- | --- |
| Callejero | Un arma y dos soldados | Robos y ataques más efectivos | Reclutar sale más barato |
| Hacker | Una PC y los primeros equipos de minería | Minería más eficiente | Puede espiar los números de sus rivales |
| Financista caído | Más capital inicial | Lavar dinero cuesta menos | Mejores rendimientos en inversiones |
| Químico | Un laboratorio chico | Más producción y de mejor calidad | Los químicos se venden más caros |
| Transportista | Un vehículo de carga | Más capacidad de contrabando | Menos pérdidas cuando caen sus envíos |
| Ex-policía | Contactos en la fuerza | Genera menos notoriedad | Recibe avisos antes de los operativos |

## Economía

La mecánica central es la diferencia entre efectivo sucio y limpio: guardar todo sucio te expone a robos e incautaciones, y lavar todo te cuesta comisiones. Es una decisión financiera constante.

### Recursos

| Recurso | Para qué sirve | Riesgo |
| --- | --- | --- |
| Efectivo sucio | Lo generan los negocios ilegales. Paga sobornos, armas y secuaces | Se puede robar o incautar |
| Efectivo limpio | Sale de lavar el sucio. Paga mejoras grandes y propiedades | Seguro, pero lavar tiene costo |
| Cripto | Sale de la minería. Reserva de valor | Cotización variable y riesgo de hackeo |
| Mercadería | Químicos, armas o contrabando que se producen y se venden | Se pierde en robos u operativos |
| Energía y salud | Acciones limitadas para encargos y combates | Se recargan con el tiempo, con techo |
| Notoriedad | Sube con cada acción ilegal | Atrae a la policía y a los rivales |
| Respeto | Experiencia: sube el nivel y desbloquea mejoras | Ninguno |

### Negocios

- **Producción** (laboratorio, granja de minería, desarmadero): genera mercadería o cripto, consume insumos y produce mucha notoriedad.
- **Distribución** (puntos de venta, garitos, rutas de contrabando): convierte mercadería en efectivo sucio.
- **Fachadas** (lavadero, concesionaria, restaurante): lavan dinero y dan un pequeño ingreso limpio.

Cada negocio tiene nivel, producción por hora, capacidad máxima de almacenamiento, mantenimiento, notoriedad generada y vulnerabilidad al robo. Al llegar al tope de almacenamiento (por ejemplo, 24 horas de producción) deja de producir, y lo no cobrado queda expuesto a golpes de otros jugadores.

**Ejemplo, minería cripto**: el costo es la electricidad (pagarla, o colgarse de la red con riesgo de detección), el ingreso depende de una cotización simulada, y el jugador decide si vender, guardar o usar lo minado para lavar.

### Negocios del MVP

La cadena del puerto tiene tres negocios y el cuartel. Las cajas pasan solas del depósito al punto de venta; cobrar y lavar son acciones manuales. Todos los valores son placeholders hasta la simulación.

| Nivel | Depósito (cajas/h) | Punto de venta (cajas/h) | Lavadero (por día) | Costo de mejora |
| --- | --- | --- | --- | --- |
| 1 | 4 | 3 | $2.500 | Abrir: depósito incluido; punto de venta $800 y lavadero $1.500 sucios |
| 2 | 6 | 5 | $4.000 | $1.500 sucios + 10 de energía |
| 3 | 9 | 7 | $6.500 | $3.000 sucios + 15 de energía |
| 4 | 13 | 10 | $10.000 | $6.000 limpios + 20 de energía |
| 5 | 19 | 14 | $16.000 | $12.000 limpios + 25 de energía |

- Cada caja se vende a $40; el lavadero cobra una comisión del 8% y admite hasta 24 h de carga. La meta es que un casual que juega bien termine la temporada con menos de 15 mil sucios; con la capacidad actual termina con unos 2 mil, así que no hizo falta subirla en los niveles 3 a 5 (subirla favorecía al intensivo). En los últimos días el objetivo es lavar todo lo posible, porque el limpio vale el doble en el ranking.
- El cuartel tiene 3 niveles y define el tamaño de la banda y la cola de trabajos: el nivel 1 da 2 lugares para secuaces y 3 en la cola; el nivel 2, 3 secuaces y 4 en la cola; el nivel 3, 4 secuaces y 5 en la cola.
- **Guardia**: un lugar por negocio, cuesta $200 sucios por día y lleva un arma. Defiende siempre el negocio, solo. Si un golpe le sale bien al atacante, queda herido. Un negocio sin guardia pierde el golpe automáticamente. Objetivo de calibración: un guardia solo gana alrededor del 40% contra una banda del mismo nivel, y con la banda en casa, alrededor del 60%.
- El personal no combatiente (químicos, choferes) y los vehículos de logística quedan para la fase 2.

**Bajo llave**: las primeras 16 h de producción sin cobrar de cada negocio, a su ritmo, no se roban en un golpe. Cada negocio lo muestra: «Bajo llave: $X · Expuesto: $Y».

### Mercado (MVP)

Una pestaña propia, separada del inventario, con puestos. Cada puesto acepta un tipo de plata, lo que le da otro motivo al lavado.

| Puesto | Vende | Paga con | Más adelante |
| --- | --- | --- | --- |
| El armero | Armas de nivel 1 y la mejora a nivel 2 | Sucio | Nivel 3, componentes y fabricación (fase 2) |
| Ferretería | Taladro y tableta | Limpio | Materiales para instalaciones (fase 2) |
| Farmacia | Venda y bomba de humo | Limpio | — |
| Médico | Curar salud y secuaces heridos | Sucio o limpio | — |
| Mercado negro | — | — | Objetos raros, materiales y venta de botín (fase 2) |

- Armas y herramientas se pueden vender al 50% de lo que costaron.
- Los objetos para imprevistos (sobre y ganzúa) y la adrenalina no se venden: salen como botín.

### Curvas de mejora

Con r > g cada nivel rinde un poco menos que el anterior, así que conviene diversificar en vez de subir siempre el mismo negocio. Las mismas curvas rigen el cuartel y los niveles de las armas.

```latex
\text{Costo}_n = C_0 \cdot r^{n} \qquad \text{Producción}_n = P_0 \cdot g^{n} \qquad r > g
```

```latex
\text{Recupero} = \frac{\text{Costo de la mejora}}{\text{Ingreso neto adicional por hora}}
```

### Lavado de dinero

Cada método combina comisión, capacidad diaria, velocidad y riesgo de detección. La regla: rápido, barato o seguro, solo dos de los tres.

| Método | Comisión | Capacidad | Velocidad | Riesgo |
| --- | --- | --- | --- | --- |
| Fachadas | Baja | Baja, sube con el nivel | Lenta | Bajo |
| Cuevas de cambio | Alta | Media | Inmediata | Medio |
| Mezcladores cripto | Media | Alta | Rápida | Medio, hackeo |
| Inmuebles subdeclarados | Baja | Muy alta, por lotes | Lenta, poco líquida | Alto si hay auditoría |
| Casino y apuestas | Variable | Media | Rápida | Bajo, pero se puede perder |

- Cada operación tiene una probabilidad de detección: si ocurre, sube la notoriedad y puede haber incautación.
- La capacidad de lavado diaria está limitada.
- El financista caído lava más barato.

### Gastos

Mantenimiento, sobornos, reposición de secuaces caídos, comisiones de lavado e insumos. Le dan destino a la plata para que no se infle dentro de la temporada.

## Acciones y progresión del personaje

La energía es el recurso central de gestión: representa el tiempo y la capacidad de moverse del jefe, y cada punto obliga a elegir entre invertir a largo plazo o sacar dinero ya. Los nombres y efectos finales de cada variable del personaje se definen más adelante.

| Recurso | Se gasta en | Valor inicial | Tiempo de llenado | Crece con |
| --- | --- | --- | --- | --- |
| Energía | Construir y mejorar instalaciones, trabajos rápidos, encargos, ataques | 100 | 28 horas | El nivel y una instalación dedicada |
| Salud | Queda en juego en cada pelea; hace falta al menos 30 para atacar | 100 | 8 horas | Fuerza (fase 2) |
| Dinero | Inversiones, mejoras, médico, reasignación de puntos | — | — | La economía |

La recarga por hora es el máximo dividido el tiempo de llenado. Cuando sube el máximo, el tiempo de llenado no cambia. No hay aguante: la salud ya limita cuánto PvP se hace por día.

- **Tiempos de llenado**: parámetros configurables. Se validan con la simulación y con un wipe completo de prueba, para comprobar que el progreso no quede trabado.
- **Dos caminos para el máximo de energía**: el nivel da un crecimiento base; una instalación dedicada (por ejemplo, una base de operaciones) lo amplía. Un jugador enfocado en energía hace más trabajos; uno enfocado en inversión genera más ingreso pasivo. Con retornos decrecientes, los dos caminos deberían encontrarse en algún punto.
- **Subir de nivel**: aumenta la energía y da puntos de mejora para atributos (salud, puntería, armadura o resistencia, cuerpo a cuerpo, tecnología, entre otros). No recarga las barras.
- **Reembolso de energía como botín**: objetos desbloqueables que devuelven parte de la energía invertida cuando un tipo de trabajo sale bien. Ejemplo: "Contacto en la aduana", los trabajos de contrabando exitosos devuelven el 30%.

### Respeto y nivel

- **Respeto** es la experiencia. Sale sobre todo de los trabajos rápidos, de los ataques ganados y, en menor medida, de construir o mejorar instalaciones.
- **Médico**: el jugador puede curarse al instante pagando con efectivo sucio o limpio. El precio sube con el nivel.
- **Nivel máximo**: 100. La curva está calibrada para que solo los más dedicados lleguen cerca del final de la temporada.

```latex
\text{Respeto para pasar al nivel } n = R_0 \cdot n^{p} \qquad 1{,}5 \le p \le 2
```

Calibrado en la simulación: R₀ = 18 (antes 40) y p = 1,7, para que los niveles 4 y 8 lleguen dentro de los 14 días de la prueba.

### Atributos (fase 2)

Los recursos son lo que se gasta o se pone en juego; los atributos hacen que cada acción salga mejor. Cada nivel da 3 puntos (unos 300 en total) y cada atributo va de 0 a 100, así que un jugador al máximo completa unos 3 de los 8. Nadie puede tenerlo todo y cada build tiene identidad: unas más orientadas al combate, otras a la economía.

| Atributo | Efecto principal | Efectos secundarios | Equipo que habilita |
| --- | --- | --- | --- |
| Fuerza | Salud máxima, daño cuerpo a cuerpo | Capacidad de carga | Armas pesadas y de corto alcance, armaduras pesadas |
| Puntería | Daño a distancia, daño crítico | Ignora un % de la cobertura (experimental) | Rifles, armas de precisión |
| Resistencia | Mitigación del daño recibido | Recuperación de salud más rápida | — |
| Agilidad | Daño con armas livianas | Robos más exitosos en trabajos, más chance de escapar | Cuchillos, pistolas |
| Tecnología | Trabajos de hackeo | Ocultamiento, minería, instalaciones electrónicas | Tabletas de hackeo, equipos electrónicos |
| Mecánica | Fabricar y mejorar armas, armaduras y vehículos | Mejores resultados de fabricación | Mesas y herramientas de taller |
| Liderazgo | Bonus para toda la banda | Pasivas de combate (un secuaz te cubre cuando recibís mucho daño) | Equipo grupal |
| Carisma | Espionaje a través de personas | Sobornos más baratos, mejores precios, mejores tratos con contactos | — |

- **Pasivas**: cada atributo da una pasiva única a los 25, 50, 75 y 100 puntos (32 en total, a definir). Ejemplo: fuerza 25 permite cargar más equipo.
- **Energía sin atributos**: solo crece con el nivel y con su instalación, para que la decisión entre energía e inversión quede en la economía.
- **Armadura**: viene solo de los objetos.
- **Requisitos de equipo**: armas y armaduras sofisticadas piden un mínimo en el atributo correspondiente (por ejemplo, armadura pesada con fuerza 40). Deben ser moderados para no forzar una sola build.
- **Reasignar puntos**: gratis hasta el nivel 10 y cada vez más caro por tramos (11–25, 26–50, 51–100). Se paga con efectivo limpio, tiene un tiempo de espera de una semana y exige desequipar todo antes, así un requisito cumplido nunca deja de cumplirse.
- Los nombres de los atributos son provisorios.

## Encargos (PvE)

Los encargos reemplazan a los trabajos del original: mantienen su progresión por maestría, pero cada uno es una decisión con riesgo. Son contra la IA. Los **golpes**, en cambio, son contra otros jugadores (ver Combate).

- **Contactos**: personajes de la IA en cada ciudad (un comisario corrupto, un importador, un puntero) ofrecen los encargos.
- **Probabilidad visible**: depende de la banda, el equipo y la especialidad, y se ve antes de aceptar.
- **Enfoque**: "rápido" da más botín y más notoriedad, y "limpio" da menos botín y menos riesgo.
- **Consecuencias del fracaso**: sube la notoriedad, se pierden secuaces o mercadería.
- **Maestría**: repetir un encargo sube su probabilidad de éxito y baja la notoriedad que genera. Completarla desbloquea el siguiente encargo del mismo contacto.
- **Cadenas con gran golpe**: la cadena de cada contacto termina en una operación grande (el blindado, el depósito fiscal, el banco), que requiere preparación y equipo específico. Es el equivalente de los jefes del original.
- **Orígenes**: cada origen tiene un contacto propio. Por ejemplo, el hacker accede a golpes informáticos.
- **Rotación**: encargos especiales diarios y semanales, pensados para el que juega solo.

**Rol durante la temporada**: en el arranque son la fuente principal de respeto y efectivo, y guían al jugador después del tutorial. Más adelante dan botín exclusivo (piezas y planos para armas, cosméticos), así que nunca dejan de valer la pena.

### Trabajos rápidos

Son acciones simples, sin cadena y con maestría propia (ver Maestría), que dan dinero líquido inmediato y cuestan energía.

- Se ordenan por niveles que se desbloquean con la experiencia. A más nivel, más riesgo y más ganancia.
- El dinero varía según el tipo y la complejidad del trabajo.
- El riesgo baja con mejor equipo, mejores soldados u objetos específicos.
- Algunos requieren herramientas (taladro, tableta de hackeo). En el MVP se compran; más adelante también salen del botín y de la fabricación.

### Trabajos del puerto (MVP)

- **Duración**: nivel 1, de 10 a 15 minutos; nivel 2, de 30 a 60 minutos; nivel 3, de 2 a 6 horas.
- **Banda ocupada**: usan 1, 2 o 3 miembros según el nivel. Mientras están afuera, la defensa queda más débil.
- **Variedad**: por nivel hay 1 trabajo genérico y 2 contextuales de la ciudad. Los contextuales dan botín de la zona y tienen una espera de 12 o 24 horas.
- **Desbloqueo**: niveles 1, 4 y 8 del jugador. Las herramientas de nivel 3 cuestan $5.000 y el botín de nivel 3 rinde alrededor de 25% más por energía que el de nivel 2.
- **Cola de trabajos**: se pueden encolar trabajos. Arranca el siguiente cuando hay miembros libres y energía suficiente; la energía se cobra al arrancar. Encolar mucho deja a la banda afuera más tiempo y la defensa más débil.

| Nivel | Trabajo | Tipo | Requisito |
| --- | --- | --- | --- |
| 1 | Cobrar una deuda chica | Genérico | — |
| 1 | Robar mercadería del muelle | Contextual | — |
| 1 | Vender desde el baúl de un auto | Contextual | — |
| 2 | Extorsionar a un comercio | Genérico | — |
| 2 | Traslado nocturno | Contextual | — |
| 2 | Robar un auto en el estacionamiento del puerto | Contextual | — |
| 3 | Asaltar un camión de carga | Genérico | Un arma de fuego en la banda |
| 3 | Abrir un contenedor aduanero | Contextual | Taladro |
| 3 | Entrar al depósito fiscal | Contextual | Tableta |

### Imprevistos

La espera de un trabajo tiene decisiones. Los trabajos de nivel 2 tienen un imprevisto y los de nivel 3, uno o dos; los de nivel 1 no tienen. Llega un aviso y hay un rato para contestar: si no se contesta, se aplica la opción segura, así que estar desconectado nunca perjudica.

- **Arriesgada**: si sale bien, más botín o menos tiempo; si sale mal, se pierde botín, alguien vuelve herido o el trabajo se cae.
- **Segura**: sin riesgo, con un costo chico (más tiempo o algo menos de botín).
- **Con objeto**: aparece solo si se tiene el objeto justo. Se gasta y da el mejor resultado sin riesgo.
- **Objetos**: sobre (coima rápida) y ganzúa son nuevos; la bomba de humo y la venda también sirven acá.
- **Abortar**: la banda vuelve y la energía no se devuelve.
- **Aparece sin aviso**: antes del imprevisto no hay ninguna pista. Cuando salta, llega el aviso, se anota en la bitácora y se abre el cuadro de decisión.
- **Descubrimiento**: el jugador no sabe de antemano qué objeto resuelve qué. La primera vez, la tercera opción se ve como un espacio bloqueado («hay otra salida, pero te falta algo»). Al terminar, un secuaz deja la pista en la bitácora y queda anotada en la libreta del jugador. Desde entonces, si tiene el objeto, la opción aparece.
- **Cómo se consiguen los objetos**: como botín de los trabajos contextuales y, a veces, al salir bien de una opción arriesgada. La tienda vende solo venda y bomba de humo. Las descripciones de los objetos son vagas a propósito.
- **A futuro**: algunos trabajos también se descubren con el tiempo, con investigación o con instalaciones.

| Imprevisto | Arriesgada | Segura | Con objeto |
| --- | --- | --- | --- |
| Pasa un patrullero | Seguir cargando (60%: terminan antes) | Esperar a que se vaya (+20% de tiempo) | Sobre: sigue de largo, sin demora |
| El sereno hace la ronda | Reducirlo (65%; si falla, un herido) | Esconderse (−15% de botín) | Bomba de humo: pasan sin ser vistos |
| Un portón con candado nuevo | Forzarlo (55%: +botín; si falla, hace ruido) | Rodear por el muelle (+25% de tiempo) | Ganzúa: se abre en silencio y suman botín |
| Un perro guardián | Pasar corriendo (60%; si falla, un herido) | Volver otra noche (se cancela, sin devolver energía) | Venda: pasan y el herido se cura |
| Un testigo en la vereda | Asustarlo (70%; si falla, −20% de botín) | Esperar a que se vaya (+15% de tiempo) | Sobre: el testigo no vio nada |
| El camión no arranca | Empujarlo en bajada (50%: sin demora) | Esperar al mecánico (+30% de tiempo) | Ganzúa: «se toma prestado» otro camión |

Los porcentajes son placeholders.

### Maestría (MVP)

Cada trabajo tiene una barra de dominio que sube al completarlo. La cola de trabajos tiene 3 lugares y crece con el cuartel (4 y 5). El límite real es la energía, no los lugares. Un ajuste de «Reserva de energía» evita que la cola arranque un trabajo si deja la energía por debajo de lo que el jugador quiere guardar para mejoras (por defecto, 0; el tutorial lo menciona antes de la primera mejora de nivel 4).

| Escalón | Veces (nivel 1 / 2 / 3) | Efecto en ese trabajo |
| --- | --- | --- |
| Bronce | 5 / 4 / 3 | −10% de duración |
| Plata | 15 / 10 / 6 | +10% de botín |
| Oro | 30 / 20 / 12 | +5% de probabilidad de éxito y revela qué objeto resuelve sus imprevistos |

- La maestría vuelve a cero en cada temporada; los logros de maestría quedan como legado.
- Las bonificaciones globales (todos los trabajos de un nivel en oro) quedan para la fase 2.

## Combate y PvP

Cuando se enfrentan un fuerte y un débil, el fuerte gana alrededor del 70% de las veces. Las decisiones del jugador (equipamiento, enfoque) pesan, y la probabilidad se ve antes de atacar.

*Banda y equipo, Fórmula y Formas de combate describen el juego completo. Lo que entra en el MVP está en Secuaces, Armas, Golpes en el MVP, Pelea por rondas, Defensa programada y Reglas de PvP.*

### Banda y equipo

- **Banda**: el jugador arranca solo y el cuartel de nivel 1 da 2 lugares. Crece con mejoras en el cuartel, que agregan lugares, vehículos y clases de secuaces siguiendo una curva de mejora.
- **Equipamiento elegido**: cada miembro tiene ranuras de equipo y el jugador decide qué lleva antes de atacar. Nada se elige automáticamente.
- **Armas por niveles**: cada arma tiene varios niveles. Subir de nivel depende de dinero y desbloqueos, no de energía. Ejemplo: pasar un arma del nivel 1 al 2 en el MVP se paga en el armero del Mercado; en la fase 2 requiere mesa de armero + componente X + dinero, y eso desbloquea el nivel 2, que después se compra o se fabrica. No se vuelve al nivel anterior.
- **Cosméticos**: de armas, vehículos y vestimenta, como recompensa. Sobreviven al wipe.

### Secuaces

- En el MVP todos son iguales: poder base 6 (el jugador tiene 10). Se arranca solo: el cuartel de nivel 1 da 2 lugares y el primer secuaz se contrata en el tutorial.
- Cada día aparecen 3 candidatos y se contratan con un pago único.
- El nombre y el apellido se sortean según el género del retrato.
- En combate pueden quedar heridos, pero no mueren. Un herido no pelea y resta poder a la organización hasta curarse.
- Un secuaz herido se recupera solo en unas horas, o al instante pagando al médico.

### Armas

Hay 4 líneas con 3 niveles cada una; el MVP usa los niveles 1 y 2. Los modificadores por enfoque y los precios son placeholders. Cada línea tiene un papel: la blanca es barata, la pistola intermedia, la escopeta pega fuerte y el subfusil es lo mejor y lo más caro. El subfusil silenciado tiene poder 8, para que justifique su precio frente a la escopeta de bombeo.

| Línea | Nivel 1 | Nivel 2 | Nivel 3 |
| --- | --- | --- | --- |
| Blanca | Navaja | Cuchillo | Machete |
| Pistola | Pistola | Pistola silenciada | Pistola con silenciador, mira y cargador ampliado |
| Escopeta | Escopeta recortada | Escopeta de bombeo | Escopeta de combate (+20% en espacios cerrados) |
| Subfusil | Subfusil | Subfusil silenciado | Subfusil con silenciador, mira y cargador ampliado |

La armadura queda fuera del MVP: la defensa sale del guardia, de las reglas programadas y de los objetos.

### Fórmula

```latex
P(\text{gana el atacante}) = \frac{A^{k}}{A^{k} + (1{,}1 \cdot D)^{k}} \qquad k = 2
```

A y D son el poder efectivo de atacante y defensor: (fuerza de la banda + equipo) × modificador del enfoque × moral. El 1,1 es la ventaja del defensor. Ninguna pelea baja del 5% ni pasa del 95%. Los valores de k y de la ventaja del defensor se ajustan en el playtest.

| Ventaja de poder (sin ventaja del defensor) | Probabilidad de ganar |
| --- | --- |
| 1,2 veces | 59% |
| 1,5 veces ("fuerte") | 69% |
| 2 veces | 80% |
| 3 veces | 90% |

### Formas de combate

- **Plan de ataque (PvP individual)**: el atacante elige un enfoque (frontal, emboscada, sigilo, asedio) y la composición de su banda. El defensor deja configurada una postura. Se resuelve con la fórmula y se narra en texto.
- **Costo de atacar**: energía, y la salud queda en juego. Para atacar se necesita al menos 30 de salud. Atacar puede dar dinero y botín.
- **Golpes**: un tablero con varios blancos de distinta dificultad y botín, heredado del tablero de robo del original. Se roba lo que otros jugadores no cobraron de sus negocios.
- **Contratos**: los jugadores ponen precio a la cabeza de otros, como la lista de recompensas del original.
- **Boosts**: consumibles tácticos de un solo uso.
- **Ices y muertes**: se cuentan y alimentan el ranking de poderío.
- **Tablero tipo Clash of Clans** (defender los negocios con piezas en una grilla): posible expansión, sin decidir.

**Golpes en el MVP**: entran en una versión simple, porque el guardia de los negocios los necesita. Un golpe ataca un negocio en lugar de al jugador: se lleva la caja sin cobrar y, si sale bien, deja herido al guardia. Cuesta 10 de energía, como atacar. El guardia defiende solo; si el negocio no tiene guardia, el golpe sale bien automáticamente. La emboscada, que ataca a un jugador mientras está en un trabajo, queda para la fase 2.

### Pelea por rondas (MVP)

La pelea se juega por rondas, como las peleas contra jefes del original. Atacar cuesta 10 de energía al empezar.

- **Sin límite de rondas**: la pelea termina cuando la salud de una de las dos organizaciones llega a 0, cuando el atacante escapa o cuando el defensor usa la bomba de humo. Hay una sola barra de salud, la de la organización; los secuaces heridos restan poder.
- **En cada ronda** el atacante elige entre atacar, usar un objeto (uno por ronda) o escapar. Después se aplica la defensa programada del rival y se resuelve el choque con la fórmula de combate.
- **Escapar** tiene un 70% de éxito (placeholder); si falla, se recibe el golpe de la ronda. La bomba de humo garantiza el escape. Escapar no es derrota: el atacante no pierde plata ni queda marcado, y el defensor suma una defensa exitosa.
- **Objetos rápidos del MVP**: venda (recupera salud), adrenalina (+30% de ataque esa ronda) y bomba de humo (escape seguro). Usar el mismo objeto más de una vez en una pelea reduce su efecto: la segunda vez rinde 50%.
- **Sin jugadas en el MVP**: sin tablero no hay distancias ni posiciones. Las jugadas por build, la distancia, las barreras y los vehículos llegan con un futuro tablero.
- La adrenalina no se vende: sale como botín de los trabajos de nivel 2 y 3.

### Defensa programada

El defensor deja reglas del tipo «si pasa X → hago Y». Se revisan en orden en cada ronda y se aplica la primera que se cumple. Nadie más las ve.

- **Condiciones**: mi salud baja del 50%, mi salud baja del 30%, es la primera ronda, el atacante usó un objeto, me atacan en un negocio.
- **Acciones**: usar venda, usar adrenalina, usar bomba de humo (corta la pelea: el atacante se lleva la mitad del botín y nadie suma la victoria), resguardar la caja (el atacante se lleva la mitad del botín, pero la defensa baja 20%), llamar a la banda (solo en negocios: los secuaces que no están en un trabajo ayudan al guardia).
- Las reglas gastan objetos del inventario del defensor.
- **MVP**: 2 reglas. Más adelante, la cantidad depende de un atributo o de lo invertido en defensa.
- Los rivales de la IA usan conjuntos de reglas armados de antemano.
- En la fase 2, el espionaje con carisma puede revelar una regla del rival.
- A futuro, las condiciones son configurables: el jugador elige el número (por ejemplo, el umbral de salud) en lugar de usar valores fijos.

### Reglas de PvP (MVP)

Todos los números son placeholders.

| Tema | Regla |
| --- | --- |
| Elegir el blanco | Lista de 5 rivales sugeridos dentro del rango, renovada cada hora; además, cualquiera del ranking que esté en rango |
| Venganza | Quien te atacó en las últimas 24 h se puede atacar aunque esté fuera de rango, con un plus de respeto |
| Rango de ataque | ±3 niveles o ±30% del nivel, lo que sea mayor. Hacia arriba da más respeto; hacia abajo, menos |
| Lo que se roba | Si gana el atacante, 5% del efectivo sucio en mano del defensor; si pierde, el atacante pierde 10% del suyo. El limpio está a salvo |
| Golpes a negocios | 50% de la caja expuesta (lo que supera lo bajo llave); en el lavadero, del sucio cargado que espera lavarse, nunca de lo ya lavado; el depósito no se golpea, porque guarda mercadería y no plata; sin tope diario, lo limita la energía; cuesta 10 de energía; el guardia defiende siempre y, sin guardia, el golpe sale bien; el negocio no se daña en el MVP |
| Ataques repetidos | Al mismo defensor en 24 h: 5%, 3%, 1,5% y después nada |
| Marca de atacado | 3 h al perder, visible para todos; quien ataca o da un golpe en ese tiempo se lleva la mitad del botín |
| Tope del defensor | Pierde plata en hasta 3 peleas o golpes por día; después solo da respeto |
| Salud mínima | Para atacar hacen falta 30 de salud. No hay inmunidad por salud baja: protegen la marca, los ataques repetidos y el tope del defensor |
| Novatos | Hasta el nivel 5 o las primeras 48 h, sin PvP (sí contra la IA); se pierde antes si ataca a un jugador |
| Respeto | Ganar suma según la diferencia de nivel; perder suma un poco |

### Derrota

- Quien pierde un ataque pierde un porcentaje de su efectivo sucio en mano y tiene una chance de perder objetos. El efectivo limpio está protegido.
- Los ataques seguidos al mismo jugador rinden cada vez menos: baja el porcentaje de dinero y la chance de botín.
- El jugador atacado queda marcado por un tiempo, a la vista de todos. Así los fuertes buscan blancos que no hayan sido atacados.
- Este sistema reemplaza la inmunidad por umbral de salud y evita que alguien se esconda bajándose la salud a propósito.

### Información antes de atacar

| Siempre visible | Aproximada | Solo espiando |
| --- | --- | --- |
| Nivel y clan | Estado de salud por franjas: intacto, golpeado, malherido | Salud exacta |
| Marca de "atacado hace poco" | Probabilidad de ganar como rango (por ejemplo, 60–75%) | Probabilidad exacta |
| Tamaño de la banda | — | Equipo y atributos |

A mitad y final de temporada se suma un duelo de puntajes. El espionaje de quien mira sale de la carisma, de objetos y de construcciones; el ocultamiento de quien es mirado sale de la tecnología, de una construcción (un centro de seguridad) y de objetos. Si gana el ocultamiento, el rango de probabilidad se ensancha y el espionaje falla. Lo siempre visible nunca se oculta, para que nadie pueda volverse invisible.

## Clanes y guerras

Los jugadores pueden aliarse en clanes para dominar barrios de una ciudad, pero disputar territorio exige requisitos altos. Los rankings individuales siguen existiendo, así que nadie está obligado a entrar en un clan.

### Estructura

- **Roles**: jefe, consejeros y soldados, con permisos distintos sobre la caja común y las declaraciones de guerra.
- **Caja común**: los miembros aportan y el clan invierte en negocios y defensas compartidas.
- **Ranking propio de clanes**.
- **Requisitos para disputar territorio** (todos): miembros activos mínimos, poder combinado mínimo e inversión de entrada para reclamar un barrio.

### Territorio

- Cada ciudad se divide en barrios que generan ingresos y dan ventajas (un barrio portuario abarata el contrabando, por ejemplo).
- El clan que controla un barrio cobra un porcentaje de lo que se mueve ahí, incluso de jugadores que no son del clan.
- Los clanes pueden expandirse a otras ciudades. El mecanismo queda pendiente hasta encontrar uno coherente; la propuesta inicial es una ciudad sede con sucursales cada vez más caras de mantener.

### Tipos de guerra

- **Guerra rankeada**: el sistema empareja clanes de nivel parecido. Se juega por puntos de ranking y no se pierde territorio.
- **Guerra por territorio**: los dos clanes apuestan barrios y el ganador se queda con lo apostado. Si el clan desafiado no acepta en un plazo X, la guerra empieza igual: el plazo sirve para prepararse.
- **La Guerra (final de temporada)**: batallas largas entre clanes, de varios días, en un mapa de barrios donde cada clan mueve sus fuerzas cada X horas (estilo Diplomacy). Define el clan campeón.

### Circuito clandestino

Es la opción para los que juegan solos, no consiguieron clan o entraron tarde, aunque está abierto a todos.

- Torneos semanales con eliminación directa, por categoría de poder individual.
- Las peleas se resuelven con los números y la preparación de cada uno.
- El equipo para el circuito no puede pagarse con la caja del clan.
- Apuestas abiertas a todo el servidor, que conectan el circuito con la economía.
- Ranking propio y premios en efectivo, equipo y prestigio.

## Policía, notoriedad e informantes

La notoriedad es la base de todo el sistema policial. Sobre ella, la policía puede ser un sistema automático o un rol jugable con cupo; el rol jugable está en borrador y no es definitivo.

### Notoriedad

- Sube con cada acción ilegal, con la ostentación y con la posición en los rankings públicos.
- Cuanto más alta, más visible quedás para la policía y para los rivales. Estar primero en patrimonio te convierte en blanco.
- Permite jugar solo por patrimonio, invirtiendo en defensa y manteniéndose bajo el radar.
- Se baja con sobornos o reduciendo la actividad.

### Policía automática

Cuando la notoriedad de un jugador supera ciertos niveles, se disparan operativos que incautan bienes.

### Rol jugable de policía (borrador)

- **Por qué elegirlo**: otra fantasía (cazar a los que cazan), ingreso estable, protección legal y un historial propio ("Comisario de la temporada").
- **Corto plazo**: sueldo fijo, acceso a la notoriedad de los jugadores, equipo provisto por la fuerza.
- **Largo plazo**: ascensos (agente, inspector, comisario, jefe), ranking propio por casos resueltos y bienes incautados, logros que sobreviven al wipe.
- **Gameplay**: investigar (notoriedad, informantes, denuncias), armar la causa hasta un mínimo de pruebas, ejecutar operativos que incautan bienes y encarcelan por tiempo limitado. Cada operativo cuesta presupuesto y está limitado por semana.
- **Sobornos**: los criminales le ofrecen plata. Aceptar da ganancia y riesgo de investigación de Asuntos Internos; si lo descubren, lo expulsan y pasa a ser criminal con el origen ex-policía.
- **Guerras de clanes**: puede intervenir con operativos contra el bando más ruidoso.
- **Cupo**: un policía cada cierta cantidad de criminales por ciudad.

### Informantes

Se integran al sistema policial: un policía recluta informantes entre los jugadores, que entregan a otros a cambio de protección o recompensas. Un informante descubierto queda marcado como buchón, y cualquiera puede atacarlo con ventaja.

## Rankings, legado e IA de relleno

Hay varios rankings por categoría y un campeón combinado de temporada, que es lo que queda en el historial con más peso.

### Rankings

- **Poderío**: guerras ganadas, ataques exitosos, ices, muertes y poder de fuego.
- **Patrimonio**: valor neto (efectivo, negocios, cripto, propiedades).
- **Territorio**: barrios controlados.
- **Campeón de temporada**: puntaje combinado.
- **Rankings propios**: clanes, circuito clandestino y policía (si existe el rol jugable).

Cada métrica tiene que resistir trampas, por ejemplo que el patrimonio no se pueda inflar comerciando entre cuentas propias. El diseño anti-trampas está pendiente.

### Rankings del MVP

- **Patrimonio**: efectivo limpio + lo invertido en negocios y cuartel + 50% del valor de armas y herramientas (su reventa) + la mitad del efectivo sucio, porque está en riesgo. Premia lavar, y equiparse no resta.
- **Poderío**: puntos por pelea ganada según la diferencia de nivel; las defensas exitosas también suman y los golpes a negocios suman menos. Contra el mismo rival en 24 h, cada victoria vale menos. Las victorias contra la IA valen la mitad.
- Se muestran los primeros 50 y la posición propia. La IA aparece marcada y no ocupa el podio ni recibe recompensas: su lugar pasa al siguiente jugador.

### Temporada de prueba

- **Día 1**: arranque, todos con protección de novato.
- **Día 7**: aviso de mitad de temporada con la posición y un resumen.
- **Día 14 a las 22:00, al cierre del servidor**: el ranking se congela. Pantalla de cierre con el podio de cada ranking y el resumen personal (patrimonio, peleas y maestrías).
- **Después**: se borra todo y quedan los logros. Todos los testers reciben el marco «Fundador» para el emblema y el podio una distinción. Encuesta corta al final.

### Bienvenida y primera sesión

Unos 15 minutos guiados que recorren todo el juego:

1. Ingreso con código de invitación.
2. Llegada: tres frases sobre el puerto, que se pueden saltar.
3. Crear la organización: nombre y emblema (combinación única en el servidor).
4. Primer trabajo guiado (robar mercadería del muelle), acelerado a 1 minuto solo esta vez.
5. Armar la cadena: abrir el punto de venta y entender depósito → venta → cobrar → lavar.
6. Contratar al primer secuaz.
7. Primera pelea guiada contra un rival de práctica: rondas, venda y escape.
8. Programar la defensa con una regla propuesta.
9. Cierre: protección de novato, temporada de 14 días, encolar trabajos antes de irse.

- **Kit inicial**: $2.000 sucios, energía llena, navaja, 2 vendas y una bomba de humo. Ningún objeto para imprevistos. El primer imprevisto llega en el primer trabajo de nivel 2, con una ayuda guiada esa única vez.
- **Testers**: botón fijo «Reportar» que guarda la pantalla actual, aviso de problemas conocidos al entrar, aviso del día 7 y encuesta final.
- **Canal**: servidor de Discord para los testers.

### Legado

Entre wipes sobreviven los logros, los cosméticos y el historial de campeones. El poder nunca sobrevive.

### IA de relleno

- Las organizaciones de la IA siguen las mismas reglas que un jugador: cobran, atacan, mejoran.
- Suben más lento que los jugadores, para dejarles margen. En el MVP, un multiplicador de ingresos de 0,80 las deja en el 74% del ritmo de un casual.
- Se ajustan solas: aparecen donde faltan jugadores en un rango de poder y se retiran a medida que entra gente.
- Tienen perfiles de comportamiento: agresiva, económica, defensiva.
- Aparecen en los rankings mientras hay pocos jugadores, para que nadie sienta que juega solo.

**Rivales del MVP**: unos 20, con las mismas reglas que un jugador. Entran de 1 a 3 veces por día, avanzan al 75% del ritmo de un jugador casual y aparecen marcados como IA. Sus nombres son de organizaciones locales, como «Los Medina» o «Los del Dique»; nunca se usa la palabra «Familia». Cada uno recibe un emblema aleatorio.

## Límites y equidad

Entrar 1 o 2 veces por día debe rendir alrededor del 85–90% de lo que rinde jugar todo el día. La ventaja del que está siempre conectado es reaccionar rápido, no producir más.

- **Acciones acumulables con techo**: energía y salud se recargan con el tiempo, como en el original. La energía tarda unas 28 horas en llenarse y la salud unas 8, así que quien entra una vez por día no desperdicia nada.
- **Tope de almacenamiento de los negocios**: al llenarse dejan de producir, así que entrar más veces no genera más.
- **Capacidad diaria de lavado**: nadie puede lavar todo de golpe.
- **Topes de PvP**: los ataques repetidos al mismo jugador rinden cada vez menos dentro de 24 h, y el defensor pierde plata en hasta 3 peleas o golpes por día (ver Reglas de PvP).
- **Protección inicial**: los novatos están protegidos durante el arranque de la temporada.
- **Rango de ataque**: solo se puede atacar a jugadores dentro de un rango de poder.
- **Recuperación para los que llegan tarde**: quien entra a mitad de temporada produce más rápido hasta alcanzar la media del servidor.

## Dirección visual e interfaz

La línea visual es la ilustración noir de novela gráfica en tinta, y la interfaz toma el esqueleto de Mafia Wars con una piel moderna.

### Estilo

| Elemento | Tratamiento |
| --- | --- |
| Ilustraciones (ciudades, negocios, escenas) | Tinta noir de novela gráfica, sombras duras, casi sin grises |
| Retratos (secuaces, rivales, contactos) | Mismo estilo de tinta, encuadre tipo foto carnet |
| Íconos | Siluetas planas, monocromas |
| Color | Un acento por ciudad, usado solo para lo importante (propuesta: puerto azul petróleo, frontera ocre, capital rojo, industrial amarillo ácido, turística magenta neón) |

### Interfaz

- **Del original**: barra superior fija con efectivo, energía, salud y nivel, cada uno con su temporizador. Navegación por pestañas en el MVP: Inicio, Trabajos, Combate, Negocios, Banda, Mercado, Inventario y Ranking. Encargos y Clan llegan en las fases 2 y 3.
- **Piel moderna**: modo oscuro, tarjetas con las ilustraciones noir, tipografía condensada para los números y el acento de la ciudad.
- **En el celular**: las pestañas pasan a una barra inferior y la barra de recursos queda arriba.

### Coherencia del arte

- El desafío principal es la coherencia entre cientos de imágenes. Se resuelve con una guía de estilo (paleta, encuadres, iluminación) y trabajando por lotes del mismo tipo de asset.
- Herramientas de apoyo: Figma (maquetas de interfaz), Inkscape (íconos), Krita (retoque), game-icons.net y Kenney (recursos libres), Google Fonts.

### Pipeline de arte

- **Íconos**: siluetas blancas en grillas, recortadas y vectorizadas con potrace (iconos.py) y coloreadas en la interfaz con máscaras CSS.
- **Ilustraciones**: grillas en blanco y negro, recortadas y normalizadas con ilustraciones.py.
- **Color sin redibujar**: colorear.py aplica un duotono o colorea solo las luces.

### Tipografía y fondo

- Bebas Neue para títulos y números, Barlow para la interfaz y Special Elite para los textos de ambiente.
- El fondo ocupa toda la pantalla: grano, viñeta y un patrón de plano de calles.
- Color de acento del puerto: #4FB3BF.

### Arte pendiente

Se hace todo junto al final del diseño del MVP.

- [x] Grilla de íconos nuevos (16), con el guardia rehecho.
- [x] 6 viñetas de imprevistos del puerto.
- [x] 6 ilustraciones de objetos: venda, bomba de humo, adrenalina, sobre, ganzúa y libreta.
- [x] Lugares: los 4 puestos del mercado, el cierre de temporada y la llegada al puerto.
- [x] 9 retratos para el jugador.
- [x] 12 escenas de pelea y defensa (dos tandas).
- [ ] Opcional: pistola de nivel 2 como el mismo modelo del nivel 1 con silenciador.
- [ ] Opcional: más retratos para la IA y los secuaces, para que se repitan menos.

**Arte a futuro (fuera del MVP)**: objetos defensivos (chalecos, protecciones), vehículos y vestimenta no tienen arte todavía. Llegan con sus sistemas en la fase 2, junto con los cosméticos de armas, defensas, vehículos y ropa.

## Nombre e identidad

El juego se llama **Blot**: en inglés, una mancha de tinta y también una mancha en el prontuario. Es corto, se dice igual en cualquier idioma y conecta con la estética de tinta. Antes del lanzamiento hay que confirmar que la marca y el dominio estén libres.

### Logo

- **Principal**: BLOT con la O reemplazada por una mancha que gotea; la gota va en el color de acento.
- **Ícono de la app**: la palabra calada dentro de una mancha grande.
- **Apilado**: símbolo arriba, palabra abajo y el lema «Ink doesn't wash out».
- **Negativo**: tinta negra sobre papel, para impresos.
- **Reducido**: en escritorio, la palabra con la mancha arriba a la izquierda de la barra superior; en celular y como favicon, solo la mancha.

### Emblemas de organización

Cada organización arma su emblema con listas cerradas, sin dibujo ni texto libre, así que no hace falta moderarlos.

- **Marco (6)**: círculo, escudo, rombo, sello dentado, chapa y mancha (esta última se desbloquea con un logro).
- **Símbolo (12)**: ancla, llave, dado, pica, daga, estrella, rayo, ojo, moneda, luna, llama y corona. En su lugar se pueden usar iniciales de 2 o 3 letras, que pasan por un filtro.
- **Color (8)**: hueso, verde agua, ocre, ladrillo, magenta, musgo, acero y lila.
- **Estilo**: lleno o contorno.

Reglas:

- En el MVP hay 3 marcos, 8 símbolos y los 8 colores. El jugador crea el suyo y los rivales de la IA reciben uno aleatorio.
- Cada combinación es única por servidor y temporada: la primera organización que la elige se la queda.
- El resto de marcos y símbolos se desbloquea con logros y temporadas, como cosmético de legado (fase 3).
- El emblema aparece en el ranking, el perfil, los avisos de ataque y, más adelante, en el mapa de territorio.
- Los símbolos son vectores dibujados en código.
- Se puede cambiar el nombre o el emblema una vez gratis por temporada. El nombre anterior queda visible para todos, así nadie se camufla después de atacar.

## Hoja de ruta

El desarrollo avanza en seis fases. Cada una tiene una condición de salida que hay que cumplir antes de pasar a la siguiente. El MVP responde una sola pregunta: **¿el loop diario de cobrar, invertir, trabajar y atacar engancha durante una temporada corta?**

**El MVP valida el loop diario antes de sumar economía y clanes.**

| Fase | Qué incluye | Condición de salida |
| --- | --- | --- |
| 0 · Simulación | Script en Python: economía, recargas y perfiles de jugador | El casual logra al menos el 85% del intensivo y nadie queda trabado |
| 1 · MVP | 1 ciudad, 3 negocios, trabajos rápidos, PvP simple y temporada de prueba de 2 semanas | Los testers siguen entrando al final de la segunda semana |
| 2 · Profundidad económica | Ciudades, orígenes, lavado, cripto, notoriedad, encargos y fabricación | Ninguna estrategia domina |
| 3 · Lo social | Clanes, territorio, guerras, circuito clandestino, contratos y golpes | Ningún clan controla todo y el que juega solo tiene su lugar |
| 4 · Temporada completa y lanzamiento | Fases, La Guerra, legado, tutorial, arte final y anti-trampas | Una temporada de 2 meses funciona de punta a punta |
| 5 · Expansiones | Policía jugable, tablero tipo Clash, expansión de clanes y eventos de temporada | — |

La economía se profundiza antes que lo social, porque el territorio de los clanes depende de que los negocios y el lavado ya estén balanceados.

### Alcance del MVP (fase 1)

| Sistema | Entra en el MVP | Queda para después |
| --- | --- | --- |
| Mundo | 1 ciudad (puerto), inicio genérico sin origen | Las otras 4 ciudades y los 6 orígenes (fase 2) |
| Recursos | Efectivo sucio y limpio, energía, salud, nivel | Cripto, mercadería compleja, notoriedad (fase 2) |
| Negocios | Depósito, punto de venta y lavadero, más el cuartel; un guardia por negocio | Catálogo completo e instalación de energía (fase 2) |
| Lavado | Solo fachadas | Los otros 4 métodos (fase 2) |
| PvE | Trabajos del puerto, niveles 1 a 3, con imprevistos, maestría y cola; herramientas compradas en el Mercado | Encargos con contactos y cadenas, reembolsos de energía (fase 2) |
| Banda | Se arranca solo; secuaces iguales (2 lugares con el cuartel de nivel 1), 3 candidatos por día, cuartel con 3 niveles | Clases de secuaces (fase 2) |
| Armas | 4 líneas de armas con los niveles 1 y 2, mejora con dinero | Nivel 3 de cada línea, mesa de armero, componentes y fabricación (fase 2) |
| Personaje | Subir de nivel aumenta la energía | Puntos de atributos (fase 2) |
| PvP | Pelea por rondas con objetos, defensa programada con 2 reglas, golpes simples a negocios, derrota con pérdida de % y marca visible | Emboscada (fase 2); contratos, boosts y más enfoques (fase 3) |
| Población | Unos 20 rivales de la IA con un solo perfil, marcados como IA | Perfiles y ajuste automático (fase 4) |
| Rankings | Patrimonio y poderío | Territorio, campeón combinado, clanes, legado (fases 3 y 4) |
| Temporada | Prueba de 2 semanas con wipe | Fases de temporada y La Guerra (fase 4) |
| Interfaz | Íconos e ilustraciones noir, logo de Blot y emblemas de organización | Arte final (fase 4) |
| Identidad | Emblema propio (3 marcos, 8 símbolos, 8 colores); la IA con emblemas aleatorios | Marcos y símbolos desbloqueables por logros y temporadas (fase 3) |

Tecnología decidida: servidor en Python (FastAPI y PostgreSQL) y aplicación web. El servidor autoritativo está desde el primer día.

### Condiciones de salida

| Fase | Se pasa a la siguiente cuando… |
| --- | --- |
| 0. Simulación | El jugador casual (2 entradas por día) obtiene al menos el 85% del progreso del intensivo y el que entra una vez por día, al menos el 75% sin PvP, los caminos de energía e inversión se cruzan antes del último cuarto de la temporada, y ningún jugador pasa más de 2 días sin poder mejorar algo (la IA queda fuera de esta condición) |
| 1. MVP | La mayoría de los testers (10 a 30, más organizaciones de la IA) sigue entrando al final de la segunda semana, nadie queda trabado y el PvP se percibe justo |
| 2. Profundidad económica | Las nuevas fuentes de ingreso no dejan una sola estrategia dominante en la simulación ni en la prueba |
| 3. Lo social | Los clanes compiten por territorio sin que uno solo controle todo y los jugadores solos siguen teniendo algo relevante que hacer |
| 4. Temporada completa | Una temporada entera de 2 meses termina con wipe, legado y La Guerra funcionando |
| 5. Expansiones | Se evalúa cada una por separado después del lanzamiento |

### Calibración de la fase 0

Decisiones tomadas con los resultados de la primera simulación. Los números siguen siendo placeholders que la simulación ajusta.

- **Perfiles**: casual, 2 entradas por día (12 y 21 h); mínimo, 1 entrada por día; intensivo, cada hora; IA, de 1 a 3 entradas por día con un multiplicador de ingresos.
- **Primera corrida**: el casual llega al 95% del intensivo sin PvP y al 86% con PvP; el que entra una vez por día, al 79% y al 72%. La IA rinde 88% del casual (meta: 75%).
- **Respeto**: R₀ = 18 y p = 1,7.
- **PvP**: robo de 5%, 3% y 1,5% del sucio en mano; perder un ataque cuesta 10% del sucio propio (la asimetría frena los ataques a ciegas); la marca y el tope del defensor valen también para los golpes; bajo llave las primeras 16 h de producción.
- **Moral**: no existe en el MVP; sale de la fórmula y vuelve en la fase 2.
- **Valores provisorios**: los que propuso la simulación (marcados `# provisorio` en `datos/parametros.toml`) se aceptan como punto de partida.
- **Segunda corrida (calibrada)**: el casual llega al 94% del intensivo sin PvP y al 86% con PvP; el que entra una vez por día, al 85% y al 73%. La IA queda en el 74% del casual con un multiplicador de 0,80. El guardia (multiplicador 5,8, refuerzo de la banda 0,2) gana 39% solo y 61% con la banda contra una banda de su nivel. El lavadero no cambió: el casual termina con unos 2 mil sucios. Con el guardia calibrado, las peleas bajan a unas 130 por temporada; se mira en la prueba si alcanza.

## Temas abiertos y próximos pasos

De aquí en adelante se trabaja un aspecto chico por vez, en orden de dependencia.

### Temas abiertos

- [x] Tecnología: aplicación web con Python o Godot. Se decide antes de la fase 1.

  Resuelto: servidor en Python (FastAPI; SQLite alcanza para la prueba y PostgreSQL queda como opción) con las reglas del juego en un módulo compartido con la simulación, y aplicación web responsive. Más adelante, la misma web envuelta para Google Play y Steam.

  Prueba del MVP: servidor en la PC de Fede, expuesto con un túnel gratuito (por ejemplo Cloudflare Tunnel), abierto de 10 a 22 durante los 14 días, con copia de seguridad diaria. El estado se calcula por marcas de tiempo, así que la producción y la energía siguen corriendo con el servidor cerrado.
- [ ] Monetización: si el juego cobra y cómo, sin caer en pay-to-win.
- [ ] Las 32 pasivas de los atributos y los nombres finales de atributos y ciudades.
- [ ] Rol jugable de policía: definir si entra y cómo.
- [ ] Mecanismo de expansión de clanes a otras ciudades.
- [ ] Diseño anti-trampas y fórmula exacta de cada ranking.
- [x] IA en rankings: si se ve marcada y si queda excluida del historial y las recompensas finales.

  Resuelto: aparece marcada y queda fuera del podio y de las recompensas.
- [ ] Tablero tipo Clash of Clans: expansión o descarte.
- [ ] Nombres y personalidad de las cinco ciudades.
- [ ] Duración definitiva de la temporada (2 meses por defecto).
- [x] Nombre del juego: Blot.

### Orden propuesto de los próximos aspectos

Hecho: la simulación de la fase 0 (cumple las condiciones de salida), el servidor con la IA y el panel de control, y la versión de escritorio de la aplicación web con la bienvenida guiada y las herramientas para testers.

1. Prueba interna, siguiendo la guía de la prueba (`docs/prueba.md` en el repositorio).
2. Prueba de 14 días con los testers y el servidor de Discord.
3. Versión para celular de la aplicación web.
4. Más adelante: empaquetar la aplicación para PC y Android. Hasta entonces se juega en el navegador.
5. Opcional: corregir la pistola de nivel 2 y sumar retratos para la IA y los secuaces.
