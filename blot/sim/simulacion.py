"""Simulación de una temporada de 14 días con perfiles de jugador.

Pendiente (fase 0, paso 4):
- Perfiles: casual (1 o 2 entradas por día), intensivo (cada hora) e IA
  (75% del ritmo del casual).
- Avanzar el reloj por pasos y aplicar las decisiones de cada perfil.
- Métricas de salida (ver condiciones de la fase 0 en docs/diseno.md):
  el casual obtiene al menos el 85% del progreso del intensivo; ningún perfil
  pasa más de 2 días sin poder mejorar algo; los desbloqueos de los niveles 4
  y 8 son alcanzables en 14 días.
- Decidir entre encolar el mismo trabajo varias veces o más lugares en la cola.
"""
