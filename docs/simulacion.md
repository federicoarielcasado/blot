# Simulación de temporada (fase 0)

```
python -m blot.sim                          # informe con todos los perfiles (5 temporadas c/u)
python -m blot.sim --semillas 20            # más temporadas por perfil
python -m blot.sim --cola 1,3,5,8           # experimento de lugares en la cola
python -m blot.sim --param nivel.respeto_base=25 --param nivel.exponente=1.5
python -m blot.sim --csv                    # serie diaria de patrimonio en salidas/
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

Política equilibrada, en cada entrada: cobrar, contestar imprevistos (objeto si
puede, si no la segura), invertir en el cuello de botella de la cadena, lavar
lo que sobra después de guardar sucio para la próxima inversión y encolar el
trabajo de mayor nivel, sin gastar la energía que hace falta para la próxima
mejora. Todavía no hay PvP entre perfiles ni compras en el Mercado.

## Resultados (10 temporadas por perfil, cola de 3)

| Perfil | Patrimonio | Nivel | Día nivel 4 | Día nivel 8 | Hueco máx. | Compró todo |
| --- | --- | --- | --- | --- | --- | --- |
| intensivo | 144.422 | 8,8 | 2,0 | 10,9 | 1,8 d | día 10,1 |
| casual | 138.377 | 8,5 | 2,0 | 11,5 | 2,0 d | día 10,6 |
| casual_1 | 114.192 | 8,0 | 3,0 | 12,8 | 2,0 d | día 12,5 |
| ia | 123.671 | 8,5 | 2,2 | 11,5 | 2,4 d | día 11,7 |

Condiciones de salida:

- ✓ casual / intensivo = 96% (mínimo 85%).
- ✗ casual_1 / intensivo = 79%.
- ✗ hueco máximo sin invertir: 2,4 días (ia; máximo 2).
- ✓ trabajos e inversión se cruzan el día 6 (antes del 10,5).
- ✓ el casual desbloquea los niveles 4 y 8 (días 2 y 11,5).
- · ia / casual = 89% (el diseño apunta a 75%).

## Hallazgos

1. **La cola no es el cuello de botella.** Con 1, 3, 5 u 8 lugares el casual
   queda entre 93% y 97% del intensivo, y casual_1 entre 74% y 80%. Lo que
   limita es la energía. La cola de 3 alcanza; no hace falta encolar más.
2. **Energía contra mejoras.** Encolar sin mirar deja al intensivo sin la
   energía de las mejoras de nivel 4 y 5 (los trabajos se la comen apenas se
   recarga). Es la tensión que busca el diseño, pero la interfaz tendría que
   avisar cuánta energía queda reservada.
3. **Se compra todo antes del día 11.** Las 20 inversiones del MVP (aperturas,
   mejoras, cuartel y secuaces) se terminan entre los días 10 y 12.5, y quedan
   30 a 50 mil sin destino. El Mercado (armas y herramientas) y el sueldo de
   los guardias todavía no están en la simulación; sin ellos falta destino
   para la plata del final.
4. **Entrar una vez al día rinde 79%.** No pierde producción ni trabajos:
   pierde porque cada inversión le llega hasta 24 h más tarde, y en 14 días
   eso se acumula (sobre todo el lavadero).
5. **La IA rinde 89% del casual**, no 75%: entrar menos no la frena lo
   suficiente. Hace falta un freno explícito al programar la IA de la fase 1.

## Calibrado en esta fase

- `nivel.respeto_base`: de 40 a 18 (con `exponente` 1,7), para que los
  desbloqueos de los niveles 4 y 8 lleguen en 14 días.
