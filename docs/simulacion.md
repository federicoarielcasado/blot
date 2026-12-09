# Simulación de temporada (fase 0)

```
python -m blot.sim                          # informe con todos los perfiles (5 temporadas c/u)
python -m blot.sim --semillas 20            # más temporadas por perfil
python -m blot.sim --cola 1,3,5,8           # experimento de lugares en la cola
python -m blot.sim --param nivel.respeto_base=25 --param nivel.exponente=1.5
python -m blot.sim --csv                    # serie diaria de patrimonio en salidas/
python -m blot.sim --pvp --semillas 5       # mundo compartido, con y sin PvP
python -m blot.sim --pvp --tope 2           # experimento: tope de peleas por atacante por día
```

`--param` prueba valores sin tocar `datos/parametros.toml`.

## Perfiles

| Perfil | Entra | Juega |
| --- | --- | --- |
| intensivo | cada hora, de 10 a 22 | política equilibrada |
| casual | 12 y 21 | política equilibrada |
| casual_1 | 21 | política equilibrada |
| ia | 1 a 3 veces al día, al azar | política equilibrada |
| trabajos | 12 y 21 | solo abre negocios y contrata; toda la energía a trabajos |
| inversion | 12 y 21 | mejora todo lo que puede; no hace trabajos |

Política equilibrada, en cada entrada:

1. Cobrar y contestar imprevistos (objeto si puede, si no la segura).
2. Médico: si la cola está trabada por un secuaz herido, lo cura.
3. Invertir: aperturas, secuaces, herramientas de los trabajos de nivel 3
   (pistola, taladro y tableta, en cuanto el nivel 8 los habilita), el cuello
   de botella de la cadena, el lavadero y el cuartel. Cuando no queda nada de
   eso, arma a la banda y a los guardias con el arma objetivo (la de más
   poder; a igual poder, la más barata).
4. Con la cadena completa, un guardia en cada negocio.
5. Lavar lo que sobra después de guardar sucio para la próxima inversión y
   para el sueldo de los guardias.
6. Encolar el trabajo de mayor nivel, sin gastar la energía de la próxima
   mejora.

Los extremos («trabajos» e «inversion») no ponen guardias ni compran armas;
«trabajos» sí compra las herramientas. Esta parte corre cada perfil solo; el
PvP está en el mundo compartido, más abajo.

## Resultados (10 temporadas por perfil, cola de 3)

| Perfil | Patrimonio | En equipo | Nivel | Día nivel 4 | Día nivel 8 | Hueco máx. | Compró todo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| intensivo | 109.281 | 39.520 | 8,6 | 2,0 | 11,0 | 1,4 d | día 11,3 |
| casual | 103.487 | 39.880 | 8,5 | 2,0 | 11,4 | 2,0 d | día 12,0 |
| casual_1 | 86.095 | 37.690 | 8,1 | 3,0 | 12,8 | 1,0 d | día 13,5 |
| ia | 90.843 | 39.880 | 8,3 | 2,2 | 11,2 | 1,9 d | día 12,5 |

«En equipo» es lo que costaron las armas y herramientas; no suma al patrimonio.
El hueco mide el tramo más largo sin **poder** mejorar nada: cuenta cada
inversión hecha y cada cierre del día en que algo ya alcanzaba (armas incluidas),
aunque el perfil no estuviera conectado.

Condiciones de salida:

- ✓ casual / intensivo = 95% (mínimo 85%).
- ✓ hueco máximo sin poder mejorar: 2,0 días (casual; máximo 2).
- ✓ trabajos e inversión se cruzan el día 6 (antes del 10,5).
- ✓ el casual desbloquea los niveles 4 y 8 (días 2 y 11,4).
- · casual_1 / intensivo = 79% (una sola entrada por día; informativo).
- · ia / casual = 88% (el diseño apunta a 75%).

## Hallazgos

1. **La cola importa solo para quien entra una vez al día.** Con 1, 3, 5 u 8
   lugares el casual queda entre 90% y 101% del intensivo; casual_1 pasa de
   70% (1 lugar) a 79% (3) y 87% (8). Con los trabajos de nivel 3 (2 a 6 horas)
   una cola larga le encadena la noche. Para el casual, 3 lugares alcanzan.

| Lugares | intensivo | casual | casual_1 | casual % | casual_1 % |
| --- | --- | --- | --- | --- | --- |
| 1 | 110.460 | 99.102 | 77.125 | 90% | 70% |
| 3 | 108.987 | 103.487 | 86.095 | 95% | 79% |
| 5 | 109.025 | 103.215 | 85.523 | 95% | 78% |
| 8 | 106.352 | 107.043 | 92.774 | 101% | 87% |

2. **Energía contra mejoras.** Encolar sin mirar deja al intensivo sin la
   energía de las mejoras de nivel 4 y 5 (los trabajos se la comen apenas se
   recarga). Es la tensión que busca el diseño, pero la interfaz tendría que
   avisar cuánta energía queda reservada.
3. **El Mercado le da destino a la plata del final.** Sin él, todo se
   compraba antes del día 11 y quedaban 30 a 50 mil sin uso. Armar a 5
   miembros y 3 guardias y comprar las herramientas se lleva unos 40 mil y
   estira las compras hasta los días 11 a 13,5. El patrimonio baja de ~138 a
   ~103 mil porque el equipo no cuenta como invertido.
4. **La escopeta de bombeo domina al subfusil silenciado**: mismo poder (7)
   por $4.000 en total contra $5.500. En sigilo el silenciado rinde más, pero
   en frontal no hay motivo para comprarlo. Precios provisorios a revisar con
   el PvP simulado.
5. **Las herramientas de nivel 3 casi no se pagan solas.** El perfil
   «trabajos» gasta $8.000 en pistola, taladro y tableta al llegar al nivel 8
   y termina con menos patrimonio que antes (53 contra 60 mil): los trabajos de
   nivel 3 rinden poco más por energía que los de nivel 2 y quedan pocos días.
6. **Entrar una vez al día rinde 79%.** No pierde producción ni trabajos:
   pierde porque cada inversión le llega hasta 24 h más tarde. Cargar el
   lavadero para 36 o 48 horas no cambia nada.
7. **La IA rinde 88% del casual**, no 75%: entrar menos no la frena lo
   suficiente. Hace falta un freno explícito al programar la IA de la fase 1.

## Mundo compartido con PvP

35 jugadores en el mismo servidor, como la prueba del diseño: 3 intensivos,
8 casuales, 4 casual_1 y 20 rivales de la IA. Las sesiones de todos corren en
orden cronológico ([mundo.py](../blot/sim/mundo.py)). Juegan la misma
política equilibrada y suman un paso de pelea antes de encolar (la banda que
sale a un trabajo no pelea):

- Reponen 2 vendas y 1 bomba de humo con el limpio que no hace falta para mejorar.
- Defensa programada: venda con la salud bajo 50% y llamar a la banda en los negocios.
- Eligen el blanco (ataque al jugador o golpe a un negocio) que más rinde:
  probabilidad × botín − (1 − probabilidad) × lo que pierden − 50 por punto de
  energía (lo que daría en trabajos). Atacan solo con 60% o más, hasta 3 veces
  por sesión y sin tocar la energía reservada para mejorar.
- El novato no ataca jugadores (perdería la protección); a la IA, sí.
- En la pelea: adrenalina de entrada, venda con la salud por la mitad y escape
  (con humo si tiene) cuando la próxima ronda perdida lo deja en cero.

Resultados con el cofre calibrado (5 corridas; patrimonio promedio por jugador):

| Perfil | Sin PvP | Con PvP | Cambio | Peleas/día | Ganadas | Botín atacando | Botín defendiendo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| intensivo | 110.383 | 117.383 | +6% | 2,9 | 71% | +30.949 | 0 |
| casual | 102.666 | 100.391 | −2% | 0,4 | 81% | +4.281 | −2.087 |
| casual_1 | 84.168 | 84.408 | 0% | 0,2 | 40% | −94 | −8.590 |
| ia | 90.752 | 85.968 | −5% | 0,9 | 53% | +486 | −4.270 |

- ✓ casual / intensivo = 86% (sin PvP, 93%).
- ✗ hueco máximo sin poder mejorar: 2,1 días (ia; sin PvP, 1,9). Apenas
  pasado: la IA entra a horas al azar y pierde algo de plata en golpes.
- · casual_1 / intensivo = 72%. Lo más que perdió un casual_1 en un día: $5.596.

### Hallazgos del PvP

1. **Sin protección, el PvP era casi todo golpes (96%).** Un golpe a una
   caja de 24 horas rendía unos $480 por punto de energía; un trabajo de
   nivel 2, unos $50. Con las reglas originales el intensivo ganaba 35%, el
   casual quedaba en 70% del intensivo y casual_1 perdía 27% de su patrimonio.
2. **Gana el que está siempre conectado.** El intensivo cobra cada hora, así
   que nunca le conviene golpearlo, y llega primero a las cajas llenas de los
   demás. Achicar el golpe, encarecerlo en energía o bajar el tope del
   defensor deja al casual entre 75% y 78%: aunque cada golpe rinda menos,
   el intensivo sigue llegando primero.
3. **El cofre de caja protege al que entra poco.** Las primeras horas de
   caja sin cobrar, a su ritmo de producción, no se pueden robar: con
   `cofre_horas = 16`, una caja cobrada dos veces por día casi nunca vale un
   golpe, y una de 24 horas expone solo las últimas 8. Sin cofre casual_1
   perdía 38 mil por temporada en golpes; con cofre, 8,6 mil.
4. **Con el cofre, el intensivo pasa a atacar al jugador.** Todos tienen
   mucho sucio en mano, porque el lavadero no da abasto, y el 10% del sucio
   rinde. Por eso el cofre solo no alcanza (76–78%) y hubo que bajar también
   lo que se roba en un ataque a 5% (y 3% y 1,5% los siguientes del día).

| Cambio (3 corridas) | casual / intensivo | casual_1 / intensivo |
| --- | --- | --- |
| Reglas originales | 71% | 44% |
| Golpe al 25% de la caja | 78% | 63% |
| Golpe de 20 o 30 de energía | 77–78% | 62% |
| Tope del defensor en 1 pérdida por día | 75% | 54% |
| Tope de 2 peleas por atacante por día (experimento) | 81% | 52% |
| Cofre de 8 h | 78% | 60% |
| Cofre de 16 h | 77% | 66% |
| Cofre de 12 h y ataque al 5% | 83% | 68% |
| **Cofre de 16 h y ataque al 5%** | **85%** (86% con 5 corridas) | **73%** |

5. **Lo que se roba y lo que se arriesga ya no son iguales.** Ganar un
   ataque se lleva 5% del sucio del rival; perderlo cuesta 10% del propio
   (`botin_efectivo_sucio`). Hace que se ataque menos a ciegas; si se quiere
   simétrico, hay que volver a correr la simulación.
6. **La marca y el tope del defensor ahora cubren los golpes**, como dice el
   diseño para el defensor en cualquier pelea. Solos casi no mueven los
   números: cada casual_1 recibe unos 2 golpes por día, por debajo del tope de 3.

## Calibrado en esta fase

- `nivel.respeto_base`: de 40 a 18 (con `exponente` 1,7), para que los
  desbloqueos de los niveles 4 y 8 lleguen en 14 días.
- `pvp.cofre_horas` (nuevo): 16. Las primeras 16 horas de caja sin cobrar no
  se roban en un golpe.
- `pvp.ataques_repetidos`: de 10/6/3% a 5/3/1,5% del sucio en mano.
- Precios del Mercado y del médico: nuevos, todos provisorios
  (`[mercado]` y `precio` en `[armas.catalogo]`).
