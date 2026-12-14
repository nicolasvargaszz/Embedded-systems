# Protocolo de grabación: Gym Coach IA (final)

Objetivo: grabar el dataset nuevo **en la misma estación que se va a usar en la demo**, y a
través del Wio (no por USB directo a la compu), para que el modelo vea en la demo exactamente el
mismo tipo de datos con el que se entrenó.

Por qué: en las sesiones del 26 y 27 de octubre, 49 de las 60 reps marcadas como mal hechas (82%)
fueron por "rango" (el ángulo nunca llegó al objetivo). Con el mismo firmware, la sesión de prueba en casa dio 100% de
reps válidas y la de la mañana de la demo 50%. Lo que cambió fue la posición de la cámara.

## 1. Armar la estación (una sola vez, con cinta métrica)

| Qué | Medida |
|---|---|
| Distancia lente a los pies de la persona | **3.0 m** |
| Altura de la lente sobre el piso | **1.0 m** |
| Inclinación de la cámara | **0°** (horizontal, ni para abajo ni para arriba) |
| Persona | **de perfil**, con el lado **derecho** hacia la cámara y la mancuerna en la mano derecha |
| Fondo | sábana lisa y mate detrás de la persona; **nadie más en cuadro** |
| Ropa | que contraste con la sábana (sábana blanca: nadie de blanco) |
| Luz | de frente o de costado; **nunca una ventana detrás de la persona** |

Marcas con cinta en el piso:

1. Una **X** a 3.0 m de la lente: ahí van los pies.
2. Una **flecha** que indique hacia dónde mira la persona (perfil puro).
3. Un **rectángulo** para las patas de la silla de la extensión, sentado también de perfil.
4. El contorno del **soporte de la cámara**.

Cómo armar el soporte con trípode, dónde va el Wio, cómo pasar los cables y el plan B sin trípode:
`GymCoachIA/docs/STATION.md`.

Antes de empezar, verificá en el panel que se vea el cuerpo **entero, de la cabeza a los pies**, también
en lo más bajo de la sentadilla. Sin tobillos no hay ángulo de rodilla.

## 2. Preparar la compu y el Wio

```bash
cd GymCoachIA
python3 tools/build.py wio --ei --no-servo --upload /dev/cu.usbmodem101   # firmware normal
```

**Cerrá el panel** (`panel.py`) y el Serial Monitor: solo un programa puede usar el puerto.
Si `grabar.py` no encuentra el puerto solo, agregale `--port /dev/cu.usbmodemXXXX`.

## 3. Qué grabar

Cada persona hace **4 ejercicios × 3 series de 60 s = 12 grabaciones** (~12 min de grabación, ~20 min
con pausas). Con 4 personas son 48 min de datos, 12 min por ejercicio.

| Serie | Variación |
|---|---|
| 1 | Exacto sobre la X, perfil puro |
| 2 | Medio paso más cerca o más lejos (±0.5 m) |
| 3 | Cuerpo girado ~15-20° respecto del perfil; si se puede, otra ropa |

Usá IDs anónimos (`p1`, `p2`, `p3`, `p4`) en vez de nombres. La lista de quién es quién queda
solo en este papel, no en los archivos.

### Cómo hacer cada ejercicio

- **Ritmo: ~2 s bajando y ~2 s subiendo.** La cámara llega al Wio a ~3 cuadros por segundo: una rep
  de 1 s son solo 3 cuadros y se pierde el punto más profundo.
- **Rango completo**: curl hasta arriba (codo bien cerrado), sentadilla hasta muslo paralelo,
  extensión hasta la pierna recta. Después de cada rep, volver a la posición inicial y quedarse un
  instante quieto.
- **Descanso** tiene que parecerse a lo que pasa de verdad entre series: estar parado quieto,
  sentado, caminar hasta la X, agarrar y dejar la mancuerna, acomodarse. No solo estar parado.
- Durante cada grabación **otra persona cuenta las reps en voz alta**. Al terminar, `grabar.py`
  pregunta cuántas fueron: escribí el número. Con eso medimos cuánto se equivoca el contador.

### Comando: una sesión por persona

```bash
python3 tools/grabar.py --sesion p1
```

Recorre las 12 grabaciones de esa persona en orden rotado: la serie 1 empieza por curl, la 2 por
sentadilla y la 3 por extensión. La serie 2 alterna cerca y lejos. Antes de cada grabación dice con voz
qué toca y qué variación hacer. Con Enter arranca una cuenta regresiva de 5 s; `s` saltea y `q` sale.
Al terminar pide las reps reales que contó la otra persona.

- Mientras graba, cada 2 s avisa qué ángulo falta y qué articulaciones necesita, por ejemplo
  `falta rodilla en 60% (necesita cadera, rodilla y tobillo)`. Ahí se reencuadra.
- Si casi no hubo cuadros con las 4 articulaciones, ofrece repetir. La grabación descartada va a
  `data/descartadas/` y no se usa para entrenar.
- **Si se corta** (cable, Ctrl+C, `q`), el mismo comando sigue desde donde quedó: saltea lo que ya
  tiene datos.
- Opciones: `--series 2 3` graba solo esas series, `--sin-voz` y `--seconds 60` (el valor por defecto).

Para una grabación suelta sigue funcionando el comando de antes:

```bash
python3 tools/grabar.py --label curl --persona p1 --lado der --serie 1 --seconds 60 --notes "base"
```

Al final de cada grabación mirá lo que imprime:

- `Actual rate: ... FPS`: tiene que dar ~3. Si da 0 o casi 0, la cámara no ve a la persona.
- `exported N contiguous CSV segments`: si N es 0, se perdieron los tobillos o la persona salió de
  cuadro. Reencuadrar y repetir esa serie.

Todo queda en `GymCoachIA/data/raw/` (crudo) y `GymCoachIA/data/ei/` (para Edge Impulse).
`data/` no se sube a GitHub.

## 4. Después de grabar

Todos los comandos se corren dentro de `GymCoachIA/`.

1. **Afinar el contador en la compu**, con el mismo código del Wio:

   ```bash
   python3 tools/replay.py data/raw            # reps reales vs contadas, por grabación
   python3 tools/replay.py data/raw --sweep    # busca los umbrales que mejor cuentan
   ```

   `--sweep` prueba `target` y `goodRest` de cada ejercicio, y `maxTorso` en la sentadilla. Puntúa con
   |reps buenas − reps reales| más las reps que contaría en el descanso. Muestra el top 5 y qué
   cambiar en `firmware/WioCoach/CoachCore.h` (`profile()`) y en `tools/panel.html` (`PROFILE`). Un
   test exige que esos dos archivos digan lo mismo. **No edita nada solo.** Para no sobreajustar,
   conviene buscar con p1 a p3 (`--sweep data/raw/*p[123]_*.csv`) y confirmar con p4
   (`replay.py data/raw/*p4_*.csv --set ...`).

2. **Separar una persona entera para test** (el F1 tiene que medir con alguien que el modelo
   nunca vio):

   ```bash
   python3 tools/split_dataset.py data/ei --output data/split --test-people p4
   ```

3. **Edge Impulse** (proyecto `gym-coach-ia`, ID 1137615). Solo se entrena con los datos nuevos:

   1. Antes de borrar nada: Dashboard → **Versioning → Store version** con el nombre "mid demo". Eso
      guarda el modelo y los datos del parcial para el informe.
   2. Data acquisition → seleccionar todo → **Delete**: borra los datos viejos (grabados con
      `coach_pc.py`, no a través del Wio).
   3. Subir el split. El uploader ya está instalado y toma la etiqueta de lo que está antes del primer
      punto del nombre (`curl.p1_der_...` → `curl`). La primera vez pide el login y el proyecto;
      `--clean` permite elegirlo de nuevo.

      ```bash
      edge-impulse-uploader --category training data/split/training/*.csv
      edge-impulse-uploader --category testing  data/split/testing/*.csv
      ```

      Si se queja del formato CSV, hay que configurar una vez el **CSV Wizard** del studio
      (columna `timestamp` en ms y los 4 ejes `codo, rodilla, cadera, torso`).
   4. **El impulse queda igual**: ventana de 2000 ms, frecuencia de 10 Hz, 4 ejes, 4 clases. Si se
      cambia la ventana, la frecuencia o las clases, `EIAdapter.h` rechaza el modelo al compilar.
      Se puede subir el stride o probar otro bloque de procesamiento, pero sin tocar esos cuatro.
   5. Entrenar y, en **Model testing**, anotar el F1 de p4: es el número del informe. Comparar con el
      0.90 del parcial, que no se medía con una persona nueva.
   6. Opcional, para el modelo que se flashea: pasar las muestras de p4 a training (Data acquisition →
      Move to training) y reentrenar. El F1 del informe sigue siendo el del punto 5.
   7. Dashboard → **Make this project public** y anotar la URL pública (es un entregable):
      `https://studio.edgeimpulse.com/public/1137615/latest`. Verificarla en una ventana privada.

4. **Instalar el modelo y flashear:**

   ```bash
   python3 tools/install_ei.py ~/Downloads/ei-gym-coach-ia-arduino-*.zip
   python3 tools/replay.py data/raw/*p4_*.csv --modelo   # antes de flashear: el modelo en la compu
   python3 tools/build.py wio --ei --no-servo --upload $(ls /dev/cu.usbmodem* | head -1)
   ~/.venvs/gym-coach/bin/python tools/panel.py --chequeo   # firmware, cámara, fps, cuerpo, EI
   ```

   `--modelo` compila la librería de EI para la Mac (una vez, ~20 s) y pasa las grabaciones por el
   mismo `EIAdapter.h` del Wio. Muestra el F1 por ventana y por persona, la matriz de confusión y qué
   haría AUTO en cada grabación: qué ejercicio elige, en cuánto tiempo, si cambia mal y cuántas reps
   cuenta contra las reales. Sirve para comparar modelos sin flashear.

   `--chequeo` muestra `ei=1137615/<versión>`: así se confirma que el Wio tiene el modelo nuevo.

## 5. El día de la demo

Armar **la misma estación** con las mismas marcas (5 minutos con la cinta métrica). Presentación:
1 minuto de contexto (problema y arquitectura en una slide) y directo a la demo en vivo, sin
explicar el hardware del kit.
