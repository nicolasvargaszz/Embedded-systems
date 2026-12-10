# Progreso de la noche (10 al 11 de dic)

Plan: `proyecto/PLAN_FINAL.md`. Una línea por ítem: estado, último commit, qué falta.

Línea base (19:41): `run_tests.py` en verde, 26 chequeos C++ y 11 tests Python.

- A1 sesión guiada de grabación: HECHO (`grabar.py --sesion p1`, retoma si se corta; 15 tests en verde). Commits d1fcb89 y 4f2c9c2 (fix: preguntar antes de guardar una toma cortada). Falta probarlo con el Wio real.
- A2 búsqueda de umbrales: HECHO (`replay.py data/raw --sweep`, test con grabaciones sintéticas). Commit 784becc. Falta correrlo con datos reales; no cambia umbrales solo.
- A3 chequeo previo y versión del firmware: HECHO (`panel.py --chequeo`; banner y STATUS con build/EI/servo; firmware --ei --no-servo compila, 120448 B). Commit 56cbbf8. Falta flashear y correrlo con el Wio.
- A4 encuadre en el panel: HECHO (botón Framing, 60 s, chequeos de cuerpo entero/lado/perfil; probado con un Wio simulado y captura headless; grabar.py manda CAM 0 al empezar). Commit 4bdced1. Falta verlo con la cámara real.
- A5 simular el modelo de EI en la Mac: HECHO (`replay.py --modelo`, `tools/host_ei.h`; la librería compila en la Mac en ~20 s, una sola vez). Con el modelo del mid demo sobre sus 194 clips: macro F1 0.853 por ventana; AUTO elige bien en 139/146 grabaciones (~2.3 s) y arrancaría una serie en 9/49 descansos. Commit 29e0f48.
- A6 comandos de Edge Impulse en el protocolo: HECHO (sección 4 de protocolo_grabacion.md: sweep, split, versionar, borrar, subir, F1, público, flashear). No se tocó EI. Commit ebdad78.

Final: run_tests 26 C++ + 23 Python OK; firmware --ei --no-servo 120448 B, self-test 67320 B. Reporte: proyecto/REPORTE_NOCHE.md.

ESTADO: TERMINADO
