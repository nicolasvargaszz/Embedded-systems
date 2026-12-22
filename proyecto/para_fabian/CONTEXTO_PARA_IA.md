# Contexto para armar el PPT final de Gym Coach IA

Pegale este archivo completo a tu IA junto con `Gym_Coach_IA_Final_Slides.pptx`, `guion_final.md` y las
imágenes de `imagenes/`. Las slides y el guion van en **inglés**. Todo lo que dice este archivo fue
medido o probado; si falta un número, no lo inventes: preguntale a Nico.

## 1. Datos del curso

- Curso: 2026 NTUST Embedded Systems (profesor David Tseng, CAVEDU). Grupo 6.
- Integrantes: Mathias Drews, Alfredo (Nico) Vargas, Juan Benegas, Fabian Ramos.
- Demo final: **martes 22/12, 10:20**. **8 minutos** por grupo, sin pasarse. Llegar tarde son -10 puntos.
- Lo que pide David para el final:
  - diagrama del circuito en **Fritzing**;
  - explicar **qué cambió desde el mid demo**;
  - informe final que extiende el del mid (ya está: `Gym_Coach_IA_Final_Report.docx`);
  - fotos lindas del proyecto;
  - subir todo a la carpeta del grupo en el Drive del curso;
  - después de la demo, comentar a los otros grupos y devolver el kit completo.

## 1b. Consejos de David para el final (están en el doc del curso, sección Dec 22)

Cómo sacar mejor nota, según el doc:
- bien preparado, completo en software y hardware, y fluido: ensayar y medir el tiempo de cada slide;
- circuito en Fritzing;
- dejar claro qué se hizo o mejoró desde el mid;
- convertir la propuesta en el informe final (Word o slides).

Su lista general de comentarios a las slides finales:
1. usar IA para mejorar la paleta de colores;
2. usar IA para analizar las slides y generar notas para cada slide;
3. ensayar; contar una historia y hacer un show, no pararse a leer;
4. tener siempre un plan B y dejar lugar para reintentar si algo falla;
5. **actualizar las fotos de la pantalla LCD** en las slides;
6. letra demasiado chica;
7. interlineado demasiado apretado;
8. demasiado espacio vacío en las slides;
9. demasiadas imágenes irrelevantes que aprietan el contenido.

Del mid demo, a todos los grupos: el sistema no tiene que parecer una pila de cables (caja o soporte);
primero la función principal y después los detalles ("big to small"); diagrama del sistema, del circuito
y flujo bien definidos; mostrar capturas, fotos o video de cada función importante.

El avance que el grupo cargó en el doc el 15/12 dice "fixed tripod camera". En realidad usamos una caja:
en las slides va "camera box".

## 2. Qué es el proyecto (una frase)

Gym Coach IA mira a la persona con una cámara de pose, reconoce qué ejercicio hace (curl de bíceps,
sentadilla, extensión de pierna o descanso), cuenta las repeticiones y rechaza las que están mal hechas.
Todo se decide en el Wio Terminal, sin nube y sin internet.

## 3. Cómo funciona

1. **Grove Vision AI V2** (cámara OV5647) corre YOLOv8n-pose y manda 17 puntos del cuerpo al Wio por I2C,
   a unos 3 cuadros por segundo.
2. El **Wio Terminal** calcula 4 ángulos del lado derecho: codo, rodilla, cadera y torso.
3. Un clasificador de **Edge Impulse** (ventana de 2 s a 10 Hz, red densa 40 y 20, int8) decide el
   ejercicio cada 200 ms. Proyecto público: studio.edgeimpulse.com/studio/1137615
4. Una **máquina de estados** por ejercicio cuenta reps válidas y errores: no llegar al rango, no volver
   al inicio, demasiado rápido, torso inclinado en la sentadilla.
5. Salidas, todas a la vez:
   - **pantalla del Wio** (esqueleto, ejercicio, reps, mensajes), LED RGB, 3 LEDs de profundidad y buzzer;
   - **app en el celular** por el Wi-Fi propio del Wio (nuevo, ver punto 5);
   - **dashboard en la laptop** por USB (gráficos de ángulos, probabilidades del modelo, rango de cada rep,
     modo proyector).

## 4. Qué cambió desde el mid demo (el eje de la presentación)

En el mid el clasificador funcionaba, pero el conteo de reps fallaba porque la cámara cambiaba de lugar
cada vez. Para el final:

| Tema | Mid demo | Final |
|---|---|---|
| Cámara | En la mano o en una mesa, distinta cada vez | Cámara y Wio dentro de una caja, lente a 1.0 m, usuario a 3.0 m de perfil derecho |
| Chequeo antes de usar | Ninguno | Vista "Framing" con la imagen y el esqueleto, y un chequeo automático |
| Datos | Grabados en la laptop, distintas distancias | Grabados a través del Wio en la estación, con voz que guía cada toma y reps contadas a mano |
| Evaluación | Validación con las mismas personas | Una persona que nunca grabó (p3, Diego) da el F1 |
| Contador en AUTO | Se reiniciaba cada vez que el modelo dudaba | Mantiene el ejercicio mientras salen reps; tolera cortes cortos de la cámara |
| Uso sin computadora | No | **App en el celular por el Wi-Fi del Wio + power bank: no hace falta laptop ni internet** |

## 5. La app del celular (nuevo, probado el 21/12)

- El Wio arma su propia red Wi-Fi (**GymCoach-IA**). El celular se conecta y abre `http://192.168.1.1`.
  No hay que instalar nada, no usa internet ni nube. **No pongas la clave del Wi-Fi en ninguna slide.**
- No hace falta un ESP32: el Wio Terminal ya trae chip de Wi-Fi (Realtek RTL8720DN).
- En la app: elegir ejercicio (Auto, Curl, Squat, Leg ext.) y meta, Start / Pause / End set, contador
  grande, barra de profundidad, un punto verde o rojo por rep con la corrección ("Go lower", "Slower",
  "Chest up"), resumen de la serie, historial y voz.
- Prueba real: serie de curl con el Wio alimentado sin laptop, **10 reps buenas y 3 con error en 1:18**,
  cámara a 3.5 fps. Captura: `imagenes/app_celular_curl_10_reps.png`.
- Limitación honesta: hoy la app se actualiza cada ~2.5 s (el número sube con algo de retraso). Hay un
  arreglo listo que se prueba esta noche; si funciona, Nico avisa.

## 6. Números reales (no usar otros)

Datos de la estación:

| Persona | Tomas | Cuadros | Cuadros con los 4 ángulos | Rol |
|---|---|---|---|---|
| p1 (Nico) | 12 | 2,384 | 1,817 (76%) | Entrenamiento, usuario de la demo |
| p2 | 8 | 1,191 | 1,178 (99%) | Entrenamiento en v5; también estaba en los datos del mid |
| p3 (Diego) | 5 | 626 | 625 (100%) | Solo test, persona nueva |

Modelos (F1 macro sobre ventanas de 200 ms):

| Modelo | F1 en p3 (persona nueva) | F1 en tomas no vistas de p1 |
|---|---|---|
| v3, mid demo | 0.92 | 0.68 |
| **v4, el que está en el Wio** | 0.81 | **0.77** |
| v5 (v4 + p2) | 0.88 | 0.73 |

- Se eligió v4 porque el usuario de la demo es p1. Con v5, en descanso arrancaba una serie falsa a los 8 s
  (con v4, a los 31 s).
- Con gente que no es p1, v4 eligió bien el ejercicio en **10 de 10** tomas.
- Contador, con el ejercicio correcto, en p2 y p3 (nunca usados para ajustar): **54 curls contados contra
  53 reales, 44 sentadillas contra 43, 37 extensiones contra 39.**
- Arreglo del contador en AUTO, una toma de sentadilla de p1: antes contaba **2 de 16**, ahora **11 de 16**.
- Estación: 3.2 fps y cuerpo entero visible en el 100% de los cuadros, con luz de frente y ropa oscura.
- Limitaciones: la cámara da ~3 fps por I2C (las sentadillas de 1 s se escapan; por eso se pide ritmo
  lento); solo se usa el lado derecho; un descanso largo en AUTO todavía puede arrancar una serie.

## 7. Cómo va a ser la demo en vivo (unos 3 de los 8 minutos)

Sin video de respaldo y sin sábana. Nico llega una hora antes para probar en el aula.

1. **Con la laptop** (caja enchufada por USB, dashboard en el proyector):
   - Nico le da su celular a David con la app abierta. David toca Auto y Start set.
   - Nico hace sentadillas: en el proyector se ven los ángulos y el ejercicio detectado; en la mano de
     David, el contador, los puntos y la voz.
   - Nico hace una sentadilla mal a propósito: punto rojo, "Go lower", el Wio pita y el LED se pone rojo.
2. **Sin la laptop:** Nico desenchufa el cable y lo pasa al power bank. El Wio arranca en ~15 s y el
   celular se reconecta solo. David elige Curl y Nico hace 5 reps: cuenta sin compu y sin internet.
   Frase para ese momento: *"The camera, the model and the counter run on the Wio. The laptop was only a
   window to look inside."*

## 8. Qué cambiar en el PPT (sugerencias de Nico; vos decidís según lo que quiere David)

- **Slide 2 (What changed):** sumar el punto de la app del celular y el uso sin computadora.
- **Slide 3 (diagrama):** agregar el Wi-Fi del Wio y el celular. Base: `imagenes/diagrama_sistema.png`.
  Ahí va también el **Fritzing** (lo tiene Mathias del mid; actualizarlo si cambió algo).
- **Slide nueva "Three ways to use it":** Standalone (pantalla, LEDs, buzzer) / Phone app / Laptop dashboard,
  con la foto de los tres juntos.
- **Slide 4 (estación):** fotos de la caja decorada y de la estación en el aula.
- **Slide 7 (demo):** la captura de la app y del dashboard.
- **Slide 8:** sumar la limitación de la app si no se arregla.
- **Guion:** cambiar *"no phone and no cloud"* por *"no cloud and no internet"*. El tiempo total sigue
  en 8 minutos: si agregás una slide, sacale tiempo a otra.

## 9. Fotos (ver `FOTOS_A_SACAR.md`)

Las saca Nico esta noche y mañana en el aula. Mientras tanto dejá los lugares marcados en las slides.

## 10. Reglas de estilo

- Inglés, frases cortas, letra grande (se lee desde el fondo del aula).
- Nada de números que no estén en este archivo o en el informe.
- No mencionar herramientas de IA en las slides.
- No mostrar la clave del Wi-Fi en ninguna foto ni slide.
- Colores actuales: fondo oscuro, verde #2ECC71 (los mismos de la caja y de la app).
