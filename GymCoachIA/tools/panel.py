#!/usr/bin/env python3
"""Live dashboard on the laptop: run it and open http://localhost:8000 (it opens by itself).

Reads what the Wio already prints over USB with STREAM 1 and no camera image, so the Wio keeps
its speed: joint angles, Edge Impulse predictions and every counted rep. Reconnects on its own
when the Wio drops or reboots, speaks in English (macOS `say`): the new exercise, the count of
each good rep and a few words of encouragement; and saves
the reps of each session as CSV in data/sesiones/. Works offline.
"""
from __future__ import annotations
import argparse
import csv
import json
import subprocess
import threading
import time
import webbrowser
from collections import Counter
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import serial
from serial.tools import list_ports

RAIZ = Path(__file__).resolve().parents[1]
HTML = Path(__file__).with_name("panel.html")
ANIMO = ["Nice one!", "Keep it up!", "Great form!", "You got this!", "Strong!", "Looking good!", "Push it!"]


def consejo(faults: int, ejercicio: str) -> str:
    """What to fix after a rep with errors, in the same words as the phone app."""
    if faults & 8: return "Chest up"
    if faults & 1: return {"sentadilla": "Go lower", "curl": "Bend more"}.get(ejercicio, "Extend fully")
    if faults & 2: return "Straighten your arm" if ejercicio == "curl" else "Back to the start"
    if faults & 4: return "Slower"
    return "Check your form"


CALLA_S = 8  # a correction is not repeated within this many seconds


def frase_rep(n: int, meta: int) -> str:
    """The coach speaks only at the milestones of a set; the other reps stay silent."""
    if meta and n == meta: return "Set complete. Great job!"
    if meta and n == meta - 1: return "Last one!"
    if meta >= 6 and n == (meta + 1) // 2: return f"Halfway. {ANIMO[meta % len(ANIMO)]}"
    return ""
CAMARA_MAX_S = 60  # the camera view slows the Wio to ~1.5 fps, so it turns itself off
ENGLISH = {"curl": "Bicep curl", "sentadilla": "Squat", "extension": "Leg extension", "descanso": "Rest"}

class Bus:
    """Events for the browser, plus the state a newly opened page needs (reps, status, exercise)."""
    def __init__(self):
        self.cond = threading.Condition()
        self.events: list[tuple[int, str]] = []
        self.seq = 0
        self.reps: list[dict] = []
        self.status = {"ok": False, "msg": "Looking for the Wio..."}
        self.exercise = ""
        self.mode: dict = {}

    def emit(self, kind: str, **data) -> None:
        with self.cond:
            self.seq += 1
            self.events.append((self.seq, json.dumps({"type": kind, **data})))
            del self.events[:-400]
            self.cond.notify_all()

    def since(self, seq: int, timeout: float) -> list[tuple[int, str]]:
        with self.cond:
            if self.seq <= seq: self.cond.wait(timeout)
            return [e for e in self.events if e[0] > seq]

    def set_status(self, ok: bool, msg: str) -> None:
        if self.status == {"ok": ok, "msg": msg}: return
        self.status = {"ok": ok, "msg": msg}
        self.emit("status", **self.status)

def buscar_wio() -> str | None:
    wio = [p.device for p in list_ports.comports() if p.vid == 0x2886]
    return wio[0] if wio else None

def numero(texto: str) -> float | None:
    return None if texto == "nan" else round(float(texto), 1)

class Lector:
    """Owns the serial port: parses the Wio's lines into events and keeps the session CSV."""
    def __init__(self, bus: Bus, port: str | None, voz: bool, iguales: int, minimo: float):
        self.bus, self.port, self.voz, self.iguales, self.minimo = bus, port, voz, iguales, minimo
        self.ultimo_consejo = 0.0
        self.candidato, self.racha = None, 0
        self.csv: Path | None = None
        self.serial: serial.Serial | None = None
        self.escribir = threading.Lock()
        self.voceando: subprocess.Popen | None = None
        self.buenas = 0  # good reps in the current set, for the spoken count
        self.camara_hasta = 0.0  # time the framing view turns off; 0 = off
        self.puntos: list | None = None  # keypoints of the frame whose image comes next

    def decir(self, texto: str) -> None:
        """Says it out loud, cutting the previous phrase so the count never falls behind."""
        if not self.voz: return
        if self.voceando and self.voceando.poll() is None: self.voceando.terminate()
        try: self.voceando = subprocess.Popen(["say", "-v", "Samantha", "-r", "200", texto])
        except OSError: pass

    def cantar_rep(self, rep: dict) -> None:
        if not rep["valid"]:
            if time.time() - self.ultimo_consejo > CALLA_S:
                self.ultimo_consejo = time.time(); self.decir(consejo(rep["faults"], rep["exercise"]))
            return
        self.buenas += 1
        frase = frase_rep(self.buenas, self.bus.mode.get("goal", 0))
        if frase: self.decir(frase)

    def guiar(self, antes: str | None, ahora: str, datos: dict) -> None:
        """Spoken guidance when a set starts, pauses, resumes or ends."""
        if ahora == "running" and antes not in ("paused", "running"):
            self.buenas = 0; self.ultimo_consejo = 0.0; self.decir("Let's go!")
        elif ahora == "done" and antes in ("running", "paused"):
            self.decir(f"Set done. {int(datos.get('good', 0))} good reps.")

    def enviar(self, comando: bytes) -> bool:
        """Command for the Wio from the page (START/END); False if it is not connected."""
        with self.escribir:
            if not self.serial: return False
            try: self.serial.write(comando + b"\n"); return True
            except (serial.SerialException, OSError): return False

    def camara(self, prender: bool) -> bool:
        """Framing view: the Wio also sends the JPEG and keypoints (CAM 1) for CAMARA_MAX_S seconds."""
        if not self.enviar(b"CAM 1" if prender else b"CAM 0"): return False
        self.camara_hasta = time.time() + CAMARA_MAX_S if prender else 0.0
        self.bus.emit("camera", on=prender, seconds=CAMARA_MAX_S if prender else 0)
        return True

    def vigilar_camara(self) -> None:
        if self.camara_hasta and time.time() > self.camara_hasta: self.camara(False)

    def correr(self) -> None:
        while True:
            port = buscar_wio() or self.port
            if not port:
                self.bus.set_status(False, "Wio not connected: plug in the USB cable"); time.sleep(1); continue
            try:
                with serial.Serial(port, 115200, timeout=0.3, write_timeout=1) as s:
                    time.sleep(0.5); s.reset_input_buffer(); s.write(b"CAM 0\nSTREAM 1\n")
                    self.serial = s
                    if self.camara_hasta: self.camara_hasta = 0.0; self.bus.emit("camera", on=False, seconds=0)
                    self.bus.set_status(True, "Live")
                    ultimo = time.time()
                    while True:
                        linea = s.readline().decode(errors="replace").strip()
                        self.vigilar_camara()
                        if not linea:
                            if time.time() - ultimo > 3: self.bus.set_status(False, "No data from the Wio: check the Vision AI cable")
                            continue
                        ultimo = time.time()
                        if linea.startswith("# GymCoachIA"): s.write(b"CAM 0\nSTREAM 1\n")  # the Wio rebooted
                        try: self.procesar(linea)
                        except (ValueError, KeyError): pass  # a garbled line (e.g. on reconnect) must not kill the reader
            except (serial.SerialException, OSError):
                self.serial = None
                self.bus.set_status(False, "Wio disconnected: reconnecting...")
                time.sleep(1)

    def procesar(self, linea: str) -> None:
        if linea.startswith("K,"):  # framing view: 17 x (x, y, score), the image follows
            v = [float(x) for x in linea[2:].split(",")]
            self.puntos = [v[i:i + 3] for i in range(0, 51, 3)] if len(v) == 51 else None
        elif linea.startswith("I,"):
            if self.camara_hasta and len(linea) > 2:
                self.bus.emit("cam", img=linea[2:], kp=self.puntos)
            self.puntos = None
        elif linea.startswith("F,"):
            partes = linea.split(",")
            if len(partes) != 8: return
            self.bus.set_status(True, "Live")
            self.bus.emit("frame", t=time.time(), side=int(partes[3]), a=[numero(x) for x in partes[4:]])
        elif linea.startswith("# ei "):
            try: probs = {k: float(v) for k, v in (par.split("=") for par in linea[5:].split())}
            except ValueError: return
            self.bus.emit("ei", probs=probs)
            self.estabilizar(probs)
        elif linea.startswith("# mode "):
            partes = linea[7:].split()
            datos = dict(par.split("=") for par in partes[1:] if "=" in par)
            antes, ahora = self.bus.mode.get("state"), partes[0] if partes else ""
            if ahora != antes: self.guiar(antes, ahora, datos)
            self.bus.mode = {"state": partes[0] if partes else "", "exercise": datos.get("exercise", ""),
                             "good": int(datos.get("good", 0)), "goal": int(datos.get("goal", 0))}
            self.bus.emit("mode", **self.bus.mode)
        elif linea.startswith("# rep "):
            campos = dict(par.split("=") for par in linea[6:].split() if "=" in par)
            contado = self.bus.mode.get("exercise") if self.bus.mode.get("state") == "running" else ""
            rep = {"t": datetime.now().strftime("%H:%M:%S"), "epoch": time.time(),
                   "exercise": contado or self.bus.exercise or "?",
                   "valid": campos.get("valid") == "1", "faults": int(campos.get("faults", 0)),
                   "ms": int(campos.get("duration_ms", 0)),
                   # deepest/highest counted angle and chest lean of this rep (empty on older firmware)
                   "min": numero(campos.get("min_deg", "nan")), "max": numero(campos.get("max_deg", "nan")),
                   "torso": numero(campos.get("torso_deg", "nan"))}
            self.bus.reps.append(rep)
            self.guardar(rep)
            self.bus.emit("rep", **rep)
            self.cantar_rep(rep)

    def estabilizar(self, probs: dict[str, float]) -> None:
        """A new exercise counts after `iguales` equal confident predictions in a row (200 ms each)."""
        etiqueta = max(probs, key=probs.get)
        if probs[etiqueta] < self.minimo: self.candidato, self.racha = None, 0; return
        self.racha = self.racha + 1 if etiqueta == self.candidato else 1
        self.candidato = etiqueta
        if self.racha >= self.iguales and etiqueta != self.bus.exercise:
            self.bus.exercise = etiqueta
            self.bus.emit("exercise", label=etiqueta)
            if self.bus.mode.get("state") != "running": self.buenas = 0  # mid-set the Wio keeps its exercise

    def guardar(self, rep: dict) -> None:
        if not self.csv:
            carpeta = RAIZ / "data" / "sesiones"; carpeta.mkdir(parents=True, exist_ok=True)
            self.csv = carpeta / f"sesion_{datetime.now():%Y%m%d_%H%M%S}.csv"
            self.csv.write_text("time,exercise,valid,faults,duration_ms,min_deg,max_deg,torso_deg\n")
        with self.csv.open("a", newline="") as f:
            csv.writer(f).writerow([rep["t"], rep["exercise"], int(rep["valid"]), rep["faults"], rep["ms"],
                                    *("" if rep[k] is None else rep[k] for k in ("min", "max", "torso"))])

def evaluar_chequeo(lineas: list[str], min_fps: float = 2.5, min_cuerpo: float = 0.8) -> list[tuple[bool, str]]:
    """PASS/FAIL list from what the Wio printed during the check (STREAM 1 + STATUS)."""
    version = next((l for l in lineas if l.startswith("# GymCoachIA")), None)
    estado = next((l for l in lineas if l.startswith("# vision_error=")), None)
    modo = next((l for l in reversed(lineas) if l.startswith("# mode ")), None)
    cuadros = [l.split(",") for l in lineas if l.startswith("F,")]
    cuadros = [c for c in cuadros if len(c) == 8]
    tiempos = [int(c[2]) for c in cuadros]
    completos = sum(all(x != "nan" for x in c[4:]) for c in cuadros)
    preds = []
    for l in lineas:
        if l.startswith("# ei "):
            try: probs = {k: float(v) for k, v in (par.split("=") for par in l[5:].split())}
            except ValueError: continue
            if probs: preds.append(max(probs.items(), key=lambda kv: kv[1]))
    r = []
    if version:
        r.append((True, "Firmware: " + version[2:]))
        r.append(("ei=0" not in version, "Edge Impulse model in the firmware" if "ei=0" not in version
                  else "Firmware without the EI model: flash with build.py wio --ei --no-servo --upload PORT"))
    else:
        r.append((False, "No version line: old firmware (before v2) or the Wio is not answering STATUS"))
    if estado:
        error = estado.split("=")[1].split()[0]
        r.append((error == "0", f"Vision AI answers (vision_error={error})" if error == "0" else
                  f"Vision AI error {error}: check the left Grove cable and the camera ribbon, replug USB"))
    else:
        r.append((False, "No STATUS answer from the Wio"))
    fps = (len(tiempos) - 1) * 1000 / (tiempos[-1] - tiempos[0]) if len(tiempos) > 1 and tiempos[-1] > tiempos[0] else 0
    r.append((fps >= min_fps, f"Camera rate {fps:.1f} fps (need {min_fps:g})"))
    parte = completos / len(cuadros) if cuadros else 0
    r.append((parte >= min_cuerpo, f"Whole body (4 angles) in {100 * parte:.0f}% of {len(cuadros)} frames (need "
              f"{100 * min_cuerpo:.0f}%)" + ("" if parte >= min_cuerpo else ": stand on the X, in profile, feet in frame")))
    if preds:
        top = Counter(p[0] for p in preds).most_common(1)[0][0]
        conf = sum(p[1] for p in preds if p[0] == top) / sum(1 for p in preds if p[0] == top)
        r.append((True, f"{len(preds)} EI predictions; mostly {top} ({100 * conf:.0f}%)"))
    else:
        r.append((False, "No EI predictions: needs the --ei firmware and the whole body in frame"))
    if modo:
        r.append((True, "Wio state: " + modo[7:]))
    return r

def chequeo(port: str | None, segundos: float) -> int:
    """Pre-demo check: reads the Wio for a few seconds, prints PASS/FAIL and frees the port."""
    port = port or buscar_wio()
    if not port:
        print("[FAIL] Wio not found: plug in the USB cable (and close the panel / Arduino IDE)"); return 1
    print(f"[PASS] Wio on {port}. Reading {segundos:g} s: stand on the X in profile and stay still...")
    lineas = []
    try:
        with serial.Serial(port, 115200, timeout=0.3, write_timeout=1) as s:
            time.sleep(0.5); s.reset_input_buffer(); s.write(b"CAM 0\nSTREAM 1\nSTATUS\n")
            fin = time.time() + segundos
            while time.time() < fin:
                linea = s.readline().decode(errors="replace").strip()
                if linea: lineas.append(linea)
            s.write(b"STREAM 0\n")
    except (serial.SerialException, OSError) as e:
        print(f"[FAIL] Cannot read {port}: {e}. Only one program can use the port: close the panel or Arduino IDE.")
        return 1
    resultado = evaluar_chequeo(lineas)
    for ok, texto in resultado: print(f"[{'PASS' if ok else 'FAIL'}] {texto}")
    malos = sum(not ok for ok, _ in resultado)
    print("All good: start the panel." if not malos else f"{malos} problem(s) above.")
    return 1 if malos else 0

def servidor(bus: Bus, puerto: int, lector: Lector) -> ThreadingHTTPServer:
    class Web(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def do_GET(self):
            if self.path == "/":
                cuerpo = HTML.read_bytes()
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(cuerpo))); self.end_headers(); self.wfile.write(cuerpo)
            elif self.path == "/events":
                self.send_response(200); self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache"); self.end_headers()
                seq = bus.seq
                inicio = [{"type": "reps", "items": bus.reps}, {"type": "status", **bus.status},
                          {"type": "exercise", "label": bus.exercise}, {"type": "mode", **bus.mode},
                          {"type": "camera", "on": bool(lector.camara_hasta),
                           "seconds": max(0, round(lector.camara_hasta - time.time()))}]
                try:
                    for e in inicio: self.wfile.write(f"data: {json.dumps(e)}\n\n".encode())
                    self.wfile.flush()
                    while True:
                        nuevos = bus.since(seq, 10)
                        for seq, e in nuevos: self.wfile.write(f"data: {e}\n\n".encode())
                        if not nuevos: self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    return
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path in ("/camera/on", "/camera/off"):
                ok = lector.camara(self.path == "/camera/on")
                self.send_response(204 if ok else 503); self.end_headers(); return
            if self.path in ("/start", "/end"):
                ok = lector.enviar(b"START" if self.path == "/start" else b"END")
                self.send_response(204 if ok else 503); self.end_headers(); return
            if self.path != "/reset": return self.send_error(404)
            bus.reps.clear(); lector.csv = None  # next rep starts a new CSV
            bus.emit("reps", items=[])
            self.send_response(204); self.end_headers()

    ThreadingHTTPServer.daemon_threads = True
    return ThreadingHTTPServer(("127.0.0.1", puerto), Web)

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", help="Serial port of the Wio (default: found automatically)")
    p.add_argument("--web", type=int, default=8000, help="Port of the page on this computer")
    p.add_argument("--sin-voz", action="store_true", help="Silent: no exercise, rep count or encouragement out loud")
    p.add_argument("--iguales", type=int, default=3, help="Equal predictions in a row to switch exercise")
    p.add_argument("--minimo", type=float, default=0.7, help="Minimum confidence of a prediction")
    p.add_argument("--chequeo", nargs="?", type=float, const=10, metavar="SECONDS",
                   help="Pre-demo check (default 10 s): firmware, camera, fps, whole body, EI; then exit")
    a = p.parse_args()
    if a.chequeo is not None: raise SystemExit(chequeo(a.port, a.chequeo))
    bus = Bus()
    lector = Lector(bus, a.port, not a.sin_voz, a.iguales, a.minimo)
    threading.Thread(target=lector.correr, daemon=True).start()
    web = servidor(bus, a.web, lector)
    url = f"http://localhost:{a.web}"
    print(f"Panel en {url}  (Ctrl+C para salir)")
    webbrowser.open(url)
    try: web.serve_forever()
    except KeyboardInterrupt: pass
    if lector.csv: print(f"Sesión guardada en {lector.csv}")

if __name__ == "__main__":
    main()
