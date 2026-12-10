# Gym Coach IA: plan para la demo final (22 dic 2026)

## Contexto

En el mid demo (A+) el profe dijo que las reps se contaban mal porque el lugar de la demo no se parecía al de
entrenamiento. Pidió un ambiente controlado y que en la final vayamos directo a la demo, sin explicar el kit.
Las 49 de 60 reps inválidas fueron por "rango": la cámara no veía el miembro de perfil.
La solución ya está decidida y en parte programada: una estación fija (lente a 3.0 m de los pies, 1.0 m de
alto, 0° de inclinación, perfil derecho, sábana lisa), un dataset nuevo grabado a través del Wio, un modelo
reentrenado y umbrales afinados con `replay.py`.

Objetivo de esta noche: **dejar toda la programación terminada.** Después solo queda grabar, entrenar,
afinar umbrales con un comando y preparar el ambiente.

Decisiones tuyas (respuestas de hoy):
- Final el **martes 22 de dic a las 10:20**. Si llegás tarde son -10 puntos del semestre. El 15 es día de
  preparación y de contarle el avance a David.
- Para el modelo nuevo se usan **solo datos nuevos** (estación + Wio). El modelo viejo queda de respaldo.
- **Sin Blynk ni XIAO.**
- Extras para esta noche: **encuadre en el panel** y **simular el modelo de EI en la Mac**.
- Para después, no para esta noche: README, COMANDOS de la final, guion y lista de mejoras.

---

## Parte A: programación de esta noche (en orden de prioridad)

Hago un commit atómico y convencional por ítem, con tu nombre y sin co-autor. Corro los tests antes de cada
commit y hago push al final. Todo va dentro de `GymCoachIA/` y no agrego carpetas nuevas.

### A1. Sesión guiada de grabación: `grabar.py --sesion p1`
Es lo que más tiempo ahorra: hoy cada persona necesita 12 comandos a mano.
- Refactor de `main()` en `tools/grabar.py`: separo `grabar_una(conexion, label, persona, lado, serie, segundos, notas)`
  para que el puerto quede abierto toda la sesión y no haya que esperar 2 s ni reabrirlo en cada grabación.
  `export`, `parse_line`, `Clock` y `RAW_HEADER` siguen viniendo de `tools/dataset.py`.
- El modo `--sesion PERSONA` recorre las 3 series × 4 ejercicios del protocolo en orden **rotado**, para que el
  cansancio no caiga siempre en el mismo ejercicio. Las notas de cada serie son base / cerca-lejos / girado.
- Antes de cada grabación avisa con voz (`say`, igual que el panel) qué toca, qué variación hacer y una cuenta
  regresiva de 5 s. Después dice "stop". `--sin-voz` la apaga.
- Al terminar cada grabación pide las reps reales, salvo en descanso, y muestra fps, % de cuadros válidos y
  segmentos exportados. Si no salió ningún segmento o hubo menos de 50% de cuadros válidos, pregunta
  **[r]epetir / [Enter] seguir / [q] salir**.
- **Se puede retomar:** si se corta, el mismo comando saltea lo que ya tiene un `.json` con segmentos
  exportados.
- Mientras graba, cada 2 s dice qué ángulo falta más (por ejemplo "rodilla: falta cadera/rodilla/tobillo"),
  para reencuadrar en el momento.
- El modo de una grabación suelta (`--label ...`) queda igual.

### A2. Búsqueda de umbrales: `replay.py --sweep`
- Para cada ejercicio recorre una grilla de `target` × `goodRest` (con `startGate` = `goodRest` − el mismo
  margen de hoy) y, en sentadilla, también `maxTorso`. Reusa `run()` y `overrides()`, que ya existen.
- Para cada combinación calcula el error |reps buenas − reps reales| sobre las grabaciones con `real_reps`,
  más los falsos positivos en descanso. Muestra el top 5 por ejercicio y la línea exacta para cambiar en
  `firmware/WioCoach/CoachCore.h` (`profile()`) y en `tools/panel.html`. Un test ya exige que esos dos
  archivos tengan los mismos umbrales.
- Esta noche no cambia los umbrales: eso se hace con datos reales, en un commit aparte.

### A3. Chequeo previo a la demo: `panel.py --chequeo` y versión en el firmware
- Firmware: `STATUS` también imprime la versión: fecha de build (`__DATE__ __TIME__`), `ei=1` o `ei=0` y, con
  EI, `EI_CLASSIFIER_PROJECT_ID/DEPLOY_VERSION`. El banner de arranque muestra lo mismo. Así sabés qué tiene
  flasheado el Wio.
- `panel.py --chequeo` usa 10 s de stream. Muestra puerto, versión, `vision_error`, fps (≥2.5), % de cuadros
  con los 4 ángulos (≥80%) y si llegan predicciones `# ei`, con PASS/FAIL en cada punto. Después sale y libera
  el puerto. Reusa `buscar_wio()` y el parseo de `Lector.procesar`.

### A4. Encuadre en el panel (extra elegido)
- Botón **"Framing"** en `tools/panel.html` y `POST /camera` en `panel.py`, que manda `CAM 1` / `CAM 0`. Reusa
  `Lector.enviar`, que hoy acepta solo START/END.
- `Lector.procesar` lee las líneas `K,...` (17 puntos) e `I,<base64>`, que ya imprime `logFrame()`. El
  navegador muestra el JPEG como `data:image/jpeg;base64` en un `<canvas>` con el esqueleto encima: tobillos,
  rodillas, etc. en verde si el score es ≥50 y en rojo si no. También muestra un texto: "cuerpo entero
  ✓/✗, alto del cuerpo = X% del cuadro".
- Se apaga solo a los 60 s, porque con imagen el Wio baja a ~1.5 fps. Ningún dato de cámara se guarda en el CSV.

### A5. Simular el modelo de EI en la Mac (extra elegido, el más arriesgado)
- Uso un segundo binario a partir de `tools/replay.cpp` con `-DREPLAY_EI=1`: compila la librería de EI
  instalada en `.arduino/user/libraries/gym-coach-ia_inferencing` junto con el mismo `EIAdapter.h` y
  `CoachCore.h` del Wio. Para eso hacen falta dos cosas:
  - Un shim mínimo de `Arduino.h` para host, con `millis()`, un `Serial` vacío y los pines `D0..D8`.
  - Las funciones de porting de EI para host: `ei_printf`, `ei_malloc`, `ei_read_timer_ms`, etc.
  Compila con `EIDSP_USE_CMSIS_DSP=0` y `EI_CLASSIFIER_TFLITE_ENABLE_CMSIS_NN=0`. Es un solo archivo nuevo de
  shim/porting, `tools/host_ei.h`.
- `replay.py --modelo` usa ese binario. Por cada ventana de 200 ms escribe `participant,truth,prediction` y se
  lo pasa a `evaluate_predictions.py`, que ya existe, para sacar el **F1 por persona y la matriz de
  confusión con la misma ventana y el mismo voto del Wio**. También simula AUTO, copiando de `WioCoach.ino`
  las ~20 líneas de `AutoWait` y `followClassifier`, y mide:
  - cuánto tarda en identificar;
  - cuántas veces cambia mal de ejercicio;
  - cuántas reps cuenta en AUTO contra las reales.
- **Plan B:** si la librería de EI no compila en host en ~1 h, lo dejo, te aviso y el F1 sale de "Model
  testing" en el studio de EI. Nada de lo demás depende de esto.

### A6. Documentar Edge Impulse en `proyecto/protocolo_grabacion.md`, sección 4
Solo comandos, sin código nuevo:
- **Antes de borrar:** en EI, Dashboard → Versioning → "Store version" (guarda el modelo del mid demo para el
  informe).
- Borrar los datos viejos.
- `edge-impulse-uploader --category training data/split/training/*.csv` y lo mismo para `testing`. El
  uploader ya está instalado y toma la etiqueta del prefijo del nombre del archivo.
- Mismo impulse: ventana de 2 s a 10 Hz, 4 ejes, 4 clases. Si se cambia la ventana o la frecuencia,
  `EIAdapter.h` rechaza el modelo al compilar.
- Opcional, después de anotar el F1 con p4 afuera: pasar el test a training y reentrenar para el modelo que
  se flashea.
- Hacer público el proyecto EI 1137615 y anotar la URL pública, que es un entregable.

### Qué NO toco esta noche
Umbrales (hacen falta datos), README, COMANDOS_DEMO, guion, Blynk/XIAO y el servo.

---

## Parte B: después de esta noche (no es programación)

| Cuándo | Qué | Quién |
|---|---|---|
| 11-13 dic | Armar la estación con cinta métrica y marcas (X a 3.0 m, flecha, rectángulo de la silla, contorno del soporte). Fijar la cinta de la cámara con cinta. | grupo |
| 11-13 dic | `grabar.py --sesion p1..p4`, ~25 min por persona. Otra persona cuenta las reps en voz alta. IDs anónimos. | grupo |
| después de grabar | `replay.py data/raw --sweep`: aplico los umbrales y flasheo. Después `split_dataset.py --test-people p4`. | yo + vos |
| 13-14 dic | EI: guardar versión, borrar, subir, entrenar, anotar el F1 de test. Exportar → `install_ei.py` → `replay.py --modelo` → flashear con `build.py wio --ei --no-servo --upload`. Probar en la estación. | vos (+ yo) |
| **15 dic (mar)** | Clase 9:30: hablar con David y **escribir el avance en el doc del curso** ("improvement from the midterm"). | grupo |
| 15-20 dic | Diagrama en **Fritzing** (no hay ninguno en el repo y Fritzing no está instalado en esta Mac). Informe final (Word/slides) a partir del del mid demo. Slides con fotos nuevas del LCD. | compañeros |
| 15-20 dic | Grabar el **video plan B** en la estación. Fotos lindas del proyecto. 2 ensayos cronometrados de 8 min, por slide. | grupo |
| antes del 22 | Subir código y materiales a `/homework_upload` del Drive (zip con `git archive`). README final y URL pública de EI. | vos + yo |
| **22 dic** | Llegar antes de las 10:20. Armar la estación (~5 min). Correr `panel.py --chequeo` y la demo. Después, **devolver el kit completo** y comentar a los otros grupos en el doc. | grupo |

Para la nota, según el doc del curso y los comentarios de David:
- Ir preparado, con software y hardware completos.
- Ensayar con tiempo por slide.
- Diagrama en Fritzing.
- Decir claro qué mejoró desde el mid demo.
- Tener plan B y dejar margen para reintentar.
- Fuentes grandes, sin espacio vacío ni imágenes de relleno.
- Contarlo como una historia, no leer.

Lo que le gustó en el mid demo: el límite de inclinación del pecho en el gráfico y que la rep mal hecha no
cuenta. Mostrarlo de nuevo.

---

## Archivos que toco
- `GymCoachIA/tools/grabar.py` (A1), `GymCoachIA/tools/replay.py` y `replay.cpp` (A2, A5),
  `GymCoachIA/tools/panel.py` y `panel.html` (A3, A4)
- `GymCoachIA/firmware/WioCoach/WioCoach.ino` (A3: versión en STATUS y en el banner; no cambia la lógica)
- Nuevo: `GymCoachIA/tools/host_ei.h` (A5, solo si compila)
- `GymCoachIA/tests/`: tests nuevos para el orden y la reanudación de la sesión, el puntaje del sweep, el
  parseo de K/I y una extensión del test con pseudo-terminal de `test_recorder_integration.py` para `--sesion`
  con cuadros sintéticos
- `proyecto/protocolo_grabacion.md` (A1 y A6: comandos nuevos)

## Verificación
1. `python3 GymCoachIA/tools/run_tests.py` en verde antes de cada commit: tests C++ con `-Werror` y unittest.
2. `python3 GymCoachIA/tools/build.py wio --ei --no-servo`, **solo compilar**, para confirmar que el firmware
   con EI sigue compilando y cabe. Con `--self-test` también.
3. `replay.py --sweep` y `--modelo` sobre una grabación sintética de los tests, y sobre `data/raw` si ya hay
   datos reales.
4. Si el Wio está enchufado esta noche, probarlo en el hardware: `panel.py --chequeo`, el botón Framing y una
   `--sesion` corta con `--seconds 10`. Si no, queda como primer paso de mañana: no puedo verificar nada
   físico sin la placa.
5. Nada pesado en la Mac: la compilación de EI en host (A5) tarda un par de minutos, te aviso antes.
