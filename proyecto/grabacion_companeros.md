# Grabación de p2, p3 y p4 (lunes 21/12)

Cada persona: unos 25 minutos, una sola sesión, en la estación de Nico (no mover la caja).
**p4 es la persona de test**: no se usa para entrenar y da el F1 del informe. Mejor si es
alguien que no grabó en el mid.

## Antes de empezar (una vez)

- Cerrar el panel del navegador (solo un programa puede usar el Wio).
- Chequeo con la persona parada en la X, de perfil derecho, 15 s quieta:

  ```bash
  cd ~/Code/embedded/GymCoachIA && ~/.venvs/gym-coach/bin/python tools/panel.py --chequeo
  ```

  Todo en PASS (cuerpo entero >= 80%).

## La sesión

```bash
cd ~/Code/embedded/GymCoachIA && ~/.venvs/gym-coach/bin/python tools/grabar.py --sesion p2 --cuenta 10
```

(`p3` y `p4` para los siguientes). La voz guía todo: Enter, 10 s para ir a la X, 60 s de
ejercicio, "Stop", volver y escribir cuántas reps hizo. Si se corta, el mismo comando sigue.

## Cómo hacerlo

- Ropa oscura, misma luz que Nico. Botella o mancuerna en la mano **derecha**.
- **Contar las reps en voz alta** y escribir el número al oír "Stop". Si se pierde la cuenta, Enter sin número.
- **Lento**: 2 s bajando, 2 s subiendo. Rango completo (curl hasta el hombro, muslo paralelo, pierna recta).
- **Extensión**: silla de perfil sobre la sábana, sentado en el borde, tobillo visible.
- **Descanso**: como entre series de verdad (caminar, tomar agua, agarrar y dejar la botella). Muy importante: es lo que evita series falsas en AUTO.
- **Serie 3 (girado)**: girar poco, unos 10°, mostrando la espalda a la cámara, no el pecho.
- Si la voz dice "No te veo...", corregir en el momento (volver a la X, perfil derecho).

## Si algo falla

- Toma con 0% de cuadros válidos o "Check Vision AI": responder `r` (repetir), luego `q`,
  reconectar el Grove en las dos puntas (puerto izquierdo) y desenchufar/enchufar el USB del Wio.
- Wio trabado en "Starting...": es la cinta de la cámara. Ver `COMANDOS_DEMO.txt`.

Al terminar cada persona, avisar a Nicolas para revisar sus datos antes de que se vaya.
