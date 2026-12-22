# Gym Coach IA — NTUST Embedded Systems 2026

Entrenador de gimnasio con TinyML: la **Grove Vision AI V2** corre un modelo de pose
(YOLOv8n-pose, 17 puntos del cuerpo), se calculan los ángulos de codo, rodilla, cadera y
torso, se cuentan repeticiones y un clasificador de **Edge Impulse** reconoce el ejercicio
(curl, sentadilla, extensión, descanso). Todo el plan está en `Guia_Gym_Coach_IA.pdf`.

## Final demo (December 22, 2026)

- **Final report:** [`proyecto/Gym_Coach_IA_Final_Report.pdf`](proyecto/Gym_Coach_IA_Final_Report.pdf) ([.docx](proyecto/Gym_Coach_IA_Final_Report.docx))
- **Slides:** [`proyecto/Gym_Coach_IA_Final_Demo.pdf`](proyecto/Gym_Coach_IA_Final_Demo.pdf) ([.pptx](proyecto/Gym_Coach_IA_Final_Demo.pptx), speaker notes inside)
- **8-minute script:** [`proyecto/guion_final_8min.md`](proyecto/guion_final_8min.md)
- **Firmware, dashboard and tools:** [`GymCoachIA/`](GymCoachIA/)
- **Edge Impulse project:** https://studio.edgeimpulse.com/studio/1137615

What the final version does: a box with the camera and the Wio Terminal recognizes the exercise
(curl, squat, leg extension, rest), counts repetitions and rejects bad ones with the reason. A
laptop dashboard shows it live with voice coaching, and a phone follows the set over the Wio's
own Wi-Fi network (http://192.168.1.1), so the box also runs from a power bank with no computer.
On people the model never saw it chose the right exercise in 10 of 10 takes and counted within
one or two repetitions per exercise.

---

## Grabar datos (sentadillas y curls) — empezá acá

Solo necesitás la **Vision AI V2** (con su cámara) enchufada por USB a la compu. No hace
falta el Wio Terminal ni Arduino.

### 1. Instalar (una sola vez)

Necesitás Python 3.10 o más nuevo y git.

**Mac / Linux**

```bash
git clone https://github.com/nicolasvargaszz/Embedded-systems.git
cd Embedded-systems/proyecto
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows** (PowerShell)

```powershell
git clone https://github.com/nicolasvargaszz/Embedded-systems.git
cd Embedded-systems\proyecto
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Grabar

Enchufá la Vision AI por USB (cable de datos, la cinta de la cámara bien calzada) y corré,
con **tu nombre** en `--persona` y el lado del cuerpo que mira a la cámara en `--lado`:

```bash
python coach_pc.py --persona juan --lado izq
```

Se abre una ventana con la cámara, el esqueleto, los ángulos y un contador de reps.
El puerto se detecta solo; si hay más de uno te los lista y lo pasás con
`--port COM5` (Windows) o `--port /dev/cu.usbmodemXXXX` (Mac).

| Tecla | Qué hace |
|---|---|
| `g` | **Modo guiado** (lo más fácil): una voz pide curl → sentadilla → extensión → descanso, 4 rondas, y graba sola |
| `1` / `2` / `3` / `4` | Graba una muestra suelta de curl / sentadilla / extensión / descanso (10 s, cuenta 3 s antes) |
| `r` | Reinicia los contadores de reps |
| `q` | Salir |

Cada muestra queda en `proyecto/datos/` como `etiqueta.persona_NNN.json` (formato de
adquisición de Edge Impulse, 10 Hz, ejes `codo, rodilla, cadera, torso`).

### 3. Cómo pararse para que los datos sirvan

- Cámara **de costado**, a 2–3 m, a la altura de la cadera, sin moverla entre muestras.
- **Todo el cuerpo en cuadro**, también en los curls: el modelo usa los cuatro ángulos. Si
  la terminal dice `OJO: casi no se vio rodilla`, repetí esa muestra con mejor encuadre.
- Una sola persona en cuadro.
- En `extension` sin máquina: sentado de costado en una silla, estirá la rodilla hasta
  quedar recta y volvé a 90°. El modelo necesita las **4 etiquetas**.
- En `descanso`: parado, caminando, acomodándose, sentado. Cualquier cosa que no sea el ejercicio.
- Mínimo **4 muestras de cada etiqueta por persona** (`g` hace exactamente eso). Si podés,
  grabá también del otro lado (`--lado der`).
- Cada persona con su propio nombre: el test se separa por persona.

### 4. Compartir los datos

**Opción A — al repo**:

```bash
git pull
git add proyecto/datos
git commit -m "Datos de juan: curl, sentadilla, descanso"
git push
```

**Opción B — directo a Edge Impulse**:
`gym-coach-ia` y guardala en un archivo `~/.ei_api_key` (o en la variable `EI_API_KEY`).
Con eso cada muestra se sube sola al terminar. Con `--test` va al set de test en lugar de
training. **Nunca subas la key al repo.**

### 5. Entrenar en Edge Impulse

Proyecto `gym-coach-ia` en [studio.edgeimpulse.com](https://studio.edgeimpulse.com).

1. **Data acquisition → Upload data**: elegí los `.json` de `proyecto/datos/`, *Infer from
   filename* para la etiqueta. Los de **una persona** van a *Testing*, los demás a *Training*.
2. **Impulse design → Create impulse**: *Window size* **2000 ms**, *Window increase* **500 ms**,
   *Frequency* **10 Hz**. Bloque de procesamiento **Flatten**, bloque de aprendizaje
   **Classification**. Los 4 ejes (`codo, rodilla, cadera, torso`) tildados, en ese orden.
3. **Flatten → Generate features**. **Classifier → Start training** (los valores por defecto andan).
4. **Model testing → Classify all**: ese es el F1 que se reporta.
5. **Deployment → Arduino library → Build**: baja un `.zip`.

### 6. Cargar el modelo en el Wio Terminal

El modelo de Edge Impulse corre en el Wio (lee los ángulos); la Vision AI corre el de pose.
Desde `GymCoachIA/`, con el Wio por USB (y la Vision AI en el puerto Grove izquierdo):

```bash
python3 tools/install_arduino.py            # una sola vez, baja el core y las librerías
python3 tools/install_ei.py ~/Downloads/ei-gym-coach-ia-arduino-*.zip
python3 tools/build.py wio --ei --upload /dev/cu.usbmodemXXXX
```

En el Wio: stick arriba/abajo hasta el ejercicio, izquierda/derecha hasta **AUTO (EI)**, apretá
el stick, hacé unas reps de calentamiento y el modelo elige el ejercicio. El cableado de
los LEDs y el RGB está en la tabla de `GymCoachIA/README.md`; probalo antes con
`python3 tools/build.py wio --self-test --no-servo --upload PUERTO`. Para el mid demo se compila
siempre con `--no-servo` (ver "Estado actual" abajo).

### Panel en la compu

Con el Wio corriendo y conectado por USB:

```bash
~/.venvs/gym-coach/bin/python GymCoachIA/tools/panel.py
```

Abre `http://localhost:8000` con el ejercicio que detecta Edge Impulse, las reps válidas y con
error de la serie actual, una barra por rep con el rango de movimiento que alcanzó contra la meta,
el gráfico de ángulos con la zona objetivo (en sentadilla también el límite de inclinación
del torso, en rojo cuando se pasa) y el resumen de la sesión. El botón **Projector** (o la tecla
**P**) pasa a una vista de pantalla completa para el proyector: contador gigante, veredicto de la
última rep y las barras de la serie. Esc vuelve al panel normal. Anuncia el ejercicio y cuenta las reps
en voz alta (`--sin-voz` para apagarlo), se reconecta solo si el Wio se cae y guarda cada sesión
en `GymCoachIA/data/sesiones/*.csv`, con el ángulo mínimo, el máximo y la inclinación del torso de
cada rep. No necesita internet.

### Si algo falla

| Síntoma | Solución |
|---|---|
| `No pude elegir el puerto solo` | Pasá `--port` con el que corresponda de la lista |
| La ventana no muestra imagen | Desenchufá y volvé a enchufar la Vision AI; cerrá cualquier otro programa que use el puerto (SenseCraft, Arduino IDE) |
| Imagen pero sin esqueleto | La Vision AI no tiene el modelo de pose: ver "Modelo de pose" abajo |
| Windows no ve el puerto | Instalá el driver USB-serial CH343 de WCH y reconectá |
| `Se desconecto la Vision AI` | Cable flojo; reconectá y volvé a correr el script |

---

## Modelo de pose (solo si hay que volver a cargarlo)

SenseCraft no trae un modelo de pose para esta placa. El que funciona es el YOLOv8n-pose 256
de Himax: `proyecto/yolov8n_pose_256_vela.tflite`.

1. Abrí [SenseCraft AI](https://sensecraft.seeed.cc/ai) en Chrome → *Workspace* → Grove Vision AI V2.
2. *Upload Model*: cualquier nombre, un objeto `person`, elegí el `.tflite`.
3. **No hay barra de progreso** y tarda unos 3 minutos. No desconectes hasta que cambie el
   *Model Name*.

Si al arrancar aparece `dw_iic_write err ... Fail:-60`, la cinta de la cámara está floja.

---

## Qué hay en el repo

| Carpeta | Qué es |
|---|---|
| `proyecto/` | `coach_pc.py` (vista + grabador de datos en la compu), el modelo de pose y `datos/` |
| `GymCoachIA/` | Firmware completo para el Wio Terminal (conteo, técnica, salidas, Edge Impulse; el puente XIAO + Blynk está escrito pero no se usa todavía) con sus herramientas y tests. Ver su propio `README.md` |
| `vision_wio/` | Prueba de Vision AI V2 → Wio por I2C con la cámara en el LCD |
| `clases/` | Checkpoints de clase (servo, micrófono, DHT20, RGB) y tareas HW1/HW2 |
| `image/` | Fotos del kit y tarjeta de pines (`componentes.jpeg`) |
| `Guia_Gym_Coach_IA.pdf` | Guía del proyecto: hardware, conexiones, dataset, plan |
| `CLAUDE.md` | Notas técnicas y trampas conocidas del hardware (vale leerlas) |

## Estado en el mid demo (27/10/2026)

Hardware que se usa: Seeed Wio Terminal, Grove Vision AI V2 + cámara OV5647, LED RGB (ánodo
común), 3 LEDs, buzzer del Wio y la laptop (voz por USB).

**No se usan todavía**, aunque el firmware los soporta:
- **Servo SG90**: colgaba el Wio por consumo; se compila con `--no-servo`.
- **Display TM1637**: el que tenemos no es el módulo de 4 pines.
- **XIAO ESP32-C3 + Blynk**: no hay dashboard todavía; queda para el final.

Modelo de Edge Impulse v1.0.3: test 86,6 %, F1 0,90; en vivo en el Wio, 86 % de aciertos.
Detalle para el documento y las slides en `proyecto/midterm_referencia.md`.
