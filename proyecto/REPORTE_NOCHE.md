# Reporte de la noche (10 de dic)

Plan: `proyecto/PLAN_FINAL.md`. Progreso ítem por ítem: `proyecto/progreso_noche.md`.
Todo está en `main`, con push, un commit por ítem y tests en verde en cada uno. No se flasheó el Wio, no se
tocó Edge Impulse ni se cambiaron umbrales. El Wio no estuvo enchufado, así que **nada se probó en hardware**.

## 1. Qué quedó hecho

| Ítem | Qué hace | Commit |
|---|---|---|
| A1 | `grabar.py --sesion p1`: las 12 grabaciones del protocolo en orden rotado, con voz, cuenta regresiva y pregunta de reps. Avisa qué articulación falta mientras graba, ofrece repetir tomas flojas o cortadas y retoma donde quedó. | d1fcb89, 4f2c9c2 |
| A2 | `replay.py --sweep`: busca `target`/`goodRest` (y `maxTorso` de la sentadilla) contra las reps reales. Muestra el top 5 y qué cambiar, sin editar nada. | 784becc |
| A3 | Firmware v2: el banner y `STATUS` dicen build, modelo EI y servo. `panel.py --chequeo` da PASS/FAIL de firmware, cámara, fps, cuerpo entero y predicciones. | 56cbbf8 |
| A4 | Botón **Framing** en el panel: imagen de la cámara con el esqueleto, chequeos de cuerpo entero, lado, alto y perfil; se apaga solo a los 60 s. `grabar.py` manda `CAM 0` al empezar. | 4bdced1 |
| A5 | `replay.py --modelo`: compila la librería de EI en la Mac (~20 s, una vez) con el mismo `EIAdapter.h`. Da F1 por ventana y por persona, matriz de confusión y qué haría AUTO. | 29e0f48 |
| A6 | Sección 4 del protocolo: sweep, split, versionar, borrar, subir con `edge-impulse-uploader`, F1, hacer público, instalar y flashear. | ebdad78 |

Algo que salió de A5 y sirve para el informe. Corrí el modelo del mid demo sobre sus propios 194 clips:
- Macro F1 por ventana: **0.853**.
- AUTO elige bien el ejercicio en **139 de 146** grabaciones y tarda ~2.3 s.
- Pero **en 9 de 49 descansos arrancaría una serie**.

No es una medición con una persona nueva (esos clips son los de entrenamiento). Es la línea base para comparar
el modelo nuevo con el mismo comando.

## 2. Qué quedó bloqueado

Nada. Lo único pendiente es la prueba física, porque el Wio no estaba conectado.

## 3. Lo que tenés que hacer vos, en orden

Todo se corre desde `~/Desktop/Code/embedded/GymCoachIA`. `build.py` y `replay.py` andan con `python3`;
`grabar.py` y `panel.py` necesitan el venv porque usan pyserial.

**Hoy o mañana, con el Wio (unos 15 min):**

1. Flashear el firmware v2. Usa el mismo modelo del mid demo; solo agrega la versión:
   ```bash
   cd ~/Desktop/Code/embedded/GymCoachIA
   python3 tools/build.py wio --ei --no-servo --upload $(ls /dev/cu.usbmodem* | head -1)
   ```
2. Chequeo. Parate de perfil frente a la cámara y esperá
   `Firmware: GymCoachIA v2 build=... ei=1137615/3 servo=0` y todo en PASS:
   ```bash
   ~/.venvs/gym-coach/bin/python tools/panel.py --chequeo
   ```
3. Panel y botón **Framing**. Fijate que aparezcan la imagen y el esqueleto, que se apague solo a los 60 s y
   que los fps vuelvan a ~3:
   ```bash
   ~/.venvs/gym-coach/bin/python tools/panel.py
   ```
4. Sesión corta de prueba (4 tomas de 10 s), después borrarla:
   ```bash
   ~/.venvs/gym-coach/bin/python tools/grabar.py --sesion prueba --series 1 --seconds 10 --output data/prueba
   rm -rf data/prueba
   ```
   Si algo de esto falla, pegame la salida y lo arreglo.

**11 al 13 de dic (estación + datos):**

5. Armar la estación con las medidas y marcas de `proyecto/protocolo_grabacion.md`, sección 1. Antes de
   grabar, usar **Framing** para encuadrar.
6. Una sesión por persona, de ~25 min cada una. Otra persona cuenta las reps en voz alta:
   ```bash
   ~/.venvs/gym-coach/bin/python tools/grabar.py --sesion p1
   ```
   Lo mismo con `p2`, `p3` y `p4`. Si se corta, el mismo comando sigue donde quedó.
7. Contador:
   ```bash
   python3 tools/replay.py data/raw
   python3 tools/replay.py data/raw/*p[123]_*.csv --sweep
   ```
   Pasame la salida, o pedime que aplique el #1 en `CoachCore.h` y `panel.html` (un test exige que coincidan),
   y lo confirmamos con p4.
8. Split con p4 afuera:
   ```bash
   python3 tools/split_dataset.py data/ei --output data/split --test-people p4
   ```

**13 y 14 de dic (Edge Impulse, a mano en el studio):**

9. Versioning → Store version "mid demo". Después Data acquisition → borrar todo. Después subir:
   ```bash
   edge-impulse-uploader --category training data/split/training/*.csv
   edge-impulse-uploader --category testing  data/split/testing/*.csv
   ```
   Mismo impulse (2 s, 10 Hz, 4 ejes, 4 clases). Entrenar, anotar el F1 de Model testing y hacer público el
   proyecto: `https://studio.edgeimpulse.com/public/1137615/latest`.
10. Exportar la librería Arduino, probarla en la compu, flashear y chequear:
    ```bash
    python3 tools/install_ei.py ~/Downloads/ei-gym-coach-ia-arduino-*.zip
    python3 tools/replay.py data/raw/*p4_*.csv --modelo
    python3 tools/build.py wio --ei --no-servo --upload $(ls /dev/cu.usbmodem* | head -1)
    ~/.venvs/gym-coach/bin/python tools/panel.py --chequeo
    ```
    Fijate en especial en la línea "started a set while resting" de `--modelo`. Es el punto flojo del modelo
    viejo.

**Fuera de la programación:**

11. **15 dic (mar), 9:30:** hablar con David y escribir el avance en el doc del curso ("improvement from the
    midterm").
12. Hasta el 20 dic:
    - Diagrama en **Fritzing**. No hay ninguno en el repo y Fritzing no está instalado en esta Mac; la
      descarga oficial es paga.
    - Informe y slides, con fotos nuevas del LCD.
    - Video plan B grabado en la estación.
    - Fotos del proyecto.
    - 2 ensayos cronometrados de 8 min.
    - Subir el código a `/homework_upload` del Drive (`git archive`).
13. **22 dic (mar):** llegar antes de las 10:20 (si llegás tarde son -10). Armar la estación, correr
    `--chequeo` y hacer la demo. Después, devolver el kit completo.

**Decisiones pendientes:**
- Aplicar los umbrales del sweep: lo hago yo cuando haya datos.
- Modelo final con p4 en training o no. El F1 del informe es siempre el de p4 afuera.
- Si querés que actualice README, COMANDOS_DEMO, guion y lista de mejoras. Quedaron fuera de esta noche,
  como acordamos.
- Quién hace el Fritzing.

## 4. Tests y build

- `python3 tools/run_tests.py`: **OK**, 26 chequeos C++ (`-Werror`) y 23 tests Python. Antes de esta noche
  eran 11. Uno de los nuevos compila y corre el modelo EI instalado; se saltea si no hay modelo.
- `build.py wio --ei --no-servo`: compila, 120,448 bytes (23% de 507,904).
- `build.py wio --self-test --no-servo`: compila, 67,320 bytes (13%).
- El panel con Framing se probó con un Wio simulado (pty) y una captura headless. Con la cámara real no se
  probó.
