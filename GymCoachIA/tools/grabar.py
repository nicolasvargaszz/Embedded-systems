#!/usr/bin/env python3
"""Record the Wio over USB and export gap-aware, 10 Hz Edge Impulse CSVs.

One recording:   python3 tools/grabar.py --label curl --persona p1 --lado der --serie 1
Whole protocol:  python3 tools/grabar.py --sesion p1
  (3 series x 4 labels from proyecto/protocolo_grabacion.md, spoken cues, resumable: run the
  same command again after a stop and it skips what is already recorded)
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from dataset import AXES, MAX_GAP_MS, RAW_HEADER, LABELS, Clock, parse_line, export

# What each angle needs from the camera, so a missing angle tells you what to reframe.
JOINTS = {"codo": "hombro, codo y muneca", "rodilla": "cadera, rodilla y tobillo",
          "cadera": "hombro, cadera y rodilla", "torso": "hombro y cadera"}
SERIES = {1: ("base", "Exacto sobre la X, perfil puro."),
          2: (None, None),  # alternates cerca / lejos, see plan_sesion()
          3: ("girado", "Cuerpo girado unos 15 a 20 grados respecto del perfil.")}
TIPS = {"descanso": "Descanso variado: parado, sentado, caminar hasta la X, agarrar y dejar la mancuerna.",
        "curl": "Lento, 2 segundos subiendo y 2 bajando, codo bien cerrado arriba.",
        "sentadilla": "Lento, 2 segundos bajando y 2 subiendo, muslo paralelo al piso.",
        "extension": "Sentado de perfil, lento, hasta la pierna recta."}
MIN_VALID = 0.5  # below this fraction of frames with all four angles, a session recording is offered again

def safe_name(value: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
        raise argparse.ArgumentTypeError("Use only letters, digits, underscores and hyphens")
    return value

def arguments(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", help="e.g. /dev/cu.usbmodem14101 or COM5")
    p.add_argument("--sesion", type=safe_name, metavar="PERSONA",
                   help="Record the whole protocol for this anonymous participant (p1..p4)")
    p.add_argument("--series", type=int, nargs="+", choices=(1, 2, 3), default=[1, 2, 3],
                   help="With --sesion: only these series (default 1 2 3)")
    p.add_argument("--sin-voz", action="store_true", help="With --sesion: no spoken cues")
    p.add_argument("--cuenta", type=int, default=5, help="With --sesion: countdown seconds before recording")
    p.add_argument("--label", choices=LABELS)
    p.add_argument("--persona", type=safe_name, help="Anonymous participant ID, e.g. p03")
    p.add_argument("--lado", choices=("izq", "der"), help="Side facing the camera (--sesion: default der)")
    p.add_argument("--serie", type=int, default=1)
    p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--output", type=Path, default=Path("data"))
    p.add_argument("--notes", default="")
    p.add_argument("--reps", type=int, help="Reps really done, counted by a person; asked at the end if omitted "
                   "(lets tools/replay.py score the counter)")
    a = p.parse_args(argv)
    if a.sesion:
        if a.label or a.persona:
            p.error("--sesion records every label for one participant; do not combine it with --label/--persona")
        a.lado = a.lado or "der"
    elif not (a.label and a.persona and a.lado):
        p.error("--label, --persona and --lado are required (or use --sesion PERSONA)")
    if a.serie < 1 or a.seconds <= 0 or a.cuenta < 0:
        p.error("--serie and --seconds must be positive")
    if a.reps is not None and a.reps < 0:
        p.error("--reps cannot be negative")
    return a

def plan_sesion(series=(1, 2, 3)):
    """(serie, label, notes, instruction) in protocol order. The label order rotates each series so
    fatigue does not always land on the same exercise; series 2 alternates closer / farther."""
    plan = []
    for serie in series:
        shift = serie - 1
        for i, label in enumerate(LABELS[shift:] + LABELS[:shift]):
            notes, how = SERIES[serie]
            if serie == 2:
                notes = "cerca" if i % 2 == 0 else "lejos"
                how = f"Medio paso mas {notes} de la camara que la X (0.5 metros)."
            plan.append((serie, label, notes, how))
    return plan

def ya_grabada(output: Path, persona: str, label: str, serie: int) -> bool:
    """True if a recording of this participant/label/series already exported data (resume)."""
    for meta in (output / "raw").glob(f"{label}.{persona}_*.json"):
        try:
            m = json.loads(meta.read_text())
        except (OSError, ValueError):
            continue
        if m.get("participant") == persona and m.get("series") == serie and m.get("exported_files"):
            return True
    return False

def missing_hint(frames) -> str:
    """Which angle is missing most often among recent frames, and the joints it needs."""
    if not frames:
        return "sin cuadros: la camara no manda nada"
    if all(f.side < 0 for f in frames):
        return "la camara no ve a nadie"
    missing = Counter(axis for f in frames for axis, v in zip(AXES, f.values)
                      if not (math.isfinite(v) and 0 <= v <= 180))
    if not missing:
        return ""
    axis, n = missing.most_common(1)[0]
    return f"falta {axis} en {100 * n // len(frames)}% (necesita {JOINTS[axis]})"

def aviso_voz(frames) -> str:
    """Short spoken warning when most recent frames lack an angle, so a person at 3 m hears it."""
    if not frames or sum(f.valid for f in frames) * 2 >= len(frames):
        return ""
    if all(f.side < 0 for f in frames):
        return "No te veo. Volvé a la X."
    missing = Counter(axis for f in frames for axis, v in zip(AXES, f.values)
                      if not (math.isfinite(v) and 0 <= v <= 180))
    axis = missing.most_common(1)[0][0] if missing else "torso"
    parte = "el brazo derecho" if axis == "codo" else "la pierna derecha"
    return f"No te veo {parte}. Perfil derecho."

class Voz:
    def __init__(self, on: bool):
        self.on = on and shutil.which("say") is not None

    def decir(self, texto: str, esperar: bool = False) -> None:
        if not self.on:
            return
        try:
            proc = subprocess.Popen(["say", "-v", "Paulina", texto])
            if esperar:
                proc.wait()
        except OSError:
            pass

def open_port(port: str | None):
    try:
        import serial
        from serial.tools import list_ports
    except ImportError:
        raise SystemExit("Install dependencies: python3 -m pip install -r requirements.txt")
    if not port:
        ports = [p for p in list_ports.comports() if p.vid == 0x2886]
        if len(ports) != 1:
            found = ", ".join(p.device for p in list_ports.comports()) or "none"
            raise SystemExit(f"Specify --port. Detected ports: {found}")
        port = ports[0].device
    try:
        connection = serial.Serial(port, 115200, timeout=0.3)
    except serial.SerialException as error:
        raise SystemExit(f"Cannot open {port}: {error}. Close the panel, Arduino IDE or Serial Monitor.")
    time.sleep(2)  # USB board reset, if any, happens before the recording
    return connection

def grabar_una(connection, label, persona, lado, serie, seconds, output: Path, notes="", reps=None, ask=None,
               voz=None):
    """Record one series on an open port. Returns the metadata written next to the raw CSV.

    With voz, it speaks "ten seconds" near the end and "stop" the moment the recording ends,
    before asking for the reps, so a person far from the screen knows when to stop."""
    import serial
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    stem = f"{label}.{persona}_{lado}_s{serie:03d}_{stamp}"
    raw = output / "raw" / f"{stem}.csv"
    raw.parent.mkdir(parents=True, exist_ok=True)
    frames = valid = 0; first_t = last_t = None
    clock = Clock(); reason = "duration"; recent = []
    try:
        with raw.open("x", newline="") as f:
            connection.reset_input_buffer()
            # CAM 0: a framing view left on by the panel would halve the frame rate of the recording
            connection.write(f"CAM 0\nSIDE {'LEFT' if lado == 'izq' else 'RIGHT'}\nSTREAM 1\n".encode())
            writer = csv.writer(f); writer.writerow(RAW_HEADER)
            started = time.monotonic(); report_at = started; warned = seconds < 20
            spoke_at = started  # no warning in the first seconds, while the person settles
            print(f"Recording {label}, participant {persona}, side {lado}. Ctrl+C stops safely.")
            try:
                while time.monotonic() - started < seconds:
                    line = connection.readline().decode("utf-8", errors="replace")
                    frame = parse_line(line)
                    if frame is not None:
                        t = clock.unwrap(frame.timestamp)
                        if last_t == t:
                            continue
                        first_t = t if first_t is None else first_t; last_t = t
                        writer.writerow((t, frame.side, *frame.values)); f.flush()
                        frames += 1; valid += frame.valid; recent.append(frame)
                    now = time.monotonic()
                    if voz and not warned and seconds - (now - started) <= 10:
                        voz.decir("Diez segundos"); warned = True
                    if now - report_at >= 2:
                        hint = missing_hint(recent)
                        aviso = aviso_voz(recent) if voz else ""
                        if aviso and now - spoke_at >= 8 and seconds - (now - started) > 12:
                            voz.decir(aviso); spoke_at = now
                        print(f"{frames} frames; {valid} with all four angles" + (f"  <- {hint}" if hint else ""))
                        report_at = now; recent = []
                    if not frames and now - started > 15:
                        raise RuntimeError("No frames. Check Wio firmware, port, camera, and close Serial Monitor.")
            except KeyboardInterrupt:
                reason = "user_stop"
            finally:
                connection.write(b"STREAM 0\n")
                if voz:
                    voz.decir("Stop." if label == "descanso" else "Stop. ¿Cuántas repeticiones?")
    except (serial.SerialException, OSError, ValueError, RuntimeError) as error:
        reason = str(error)
        print(f"Recording stopped: {error}")
    if not raw.exists():
        return None
    if ask is None:
        ask = sys.stdin.isatty()
    real_reps = reps
    if real_reps is None and label != "descanso" and ask:
        try:
            answer = input("How many reps were really done? (Enter to skip) ").strip()
        except (EOFError, KeyboardInterrupt):  # Ctrl+C here keeps the take, without a count
            answer = ""
        real_reps = int(answer) if answer.isdigit() else None
    outputs = export(raw, output / "ei") if frames else []
    duration = ((last_t - first_t) / 1000) if frames > 1 else 0
    fps = (frames - 1) / duration if duration else 0
    metadata = dict(label=label, participant=persona, side=lado, series=serie,
                    notes=notes, real_reps=real_reps, frames=frames, valid_frames=valid, actual_fps=round(fps, 3),
                    duration_seconds=duration, stopped_because=reason, axes=list(AXES),
                    exported_files=[str(p) for p in outputs], sample_interval_ms=100,
                    max_interpolation_gap_ms=MAX_GAP_MS, raw_file=str(raw))
    raw.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Raw: {raw}\nActual rate: {fps:.2f} FPS; exported {len(outputs)} contiguous CSV segments.")
    if fps < 8:
        print("Acquisition is slow. Measure it before training; 10 Hz export does not create new camera observations.")
    if not outputs:
        print("No segment had 20 valid samples. Reframe all six joints on the selected side and record again.")
    return metadata

def descartar(meta: dict, output: Path) -> None:
    """Move a failed attempt out of raw/ and ei/ (kept in descartadas/, never trained on)."""
    dest = output / "descartadas"; dest.mkdir(parents=True, exist_ok=True)
    raw = Path(meta["raw_file"])
    for path in [raw, raw.with_suffix(".json"), *map(Path, meta["exported_files"])]:
        if path.exists():
            shutil.move(str(path), str(dest / path.name))

def pedir(texto: str) -> str:
    try:
        return input(texto).strip().lower()
    except EOFError:
        return "q"

def recorrer(connection, args, pendientes, voz, hechas) -> int:
    persona = args.sesion
    for n, (serie, label, notes, how) in enumerate(pendientes, 1):
        while True:
            print(f"\n[{n}/{len(pendientes)}] Serie {serie}: {label.upper()} ({notes}). {how}\n  {TIPS[label]}")
            voz.decir(f"Ahora {label}, serie {serie}. {how} {TIPS[label] if label == 'descanso' else ''}")
            answer = pedir("Enter para empezar, s para saltear, q para salir: ")
            if answer == "q":
                return 1
            if answer == "s":
                break
            for i in range(args.cuenta, 0, -1):
                print(f"  {i}...", flush=True); voz.decir(str(i)); time.sleep(1)
            voz.decir("Ya")
            meta = grabar_una(connection, label, persona, args.lado, serie, args.seconds, args.output,
                              notes=notes, ask=True, voz=voz)
            if meta is None:
                print("No se pudo grabar (puerto). Revisar el cable.")
                return 1
            ratio = meta["valid_frames"] / meta["frames"] if meta["frames"] else 0
            print(f"  -> {meta['actual_fps']:.1f} fps, {100 * ratio:.0f}% cuadros validos, "
                  f"{len(meta['exported_files'])} segmentos, reps reales: {meta['real_reps']}")
            cortada = meta["stopped_because"] == "user_stop"
            if meta["exported_files"] and ratio >= MIN_VALID and not cortada:
                hechas.append(meta); break
            print("  Cortada con Ctrl+C antes de tiempo." if cortada else
                  "  Grabacion floja: casi sin cuadros con las 4 articulaciones.")
            answer = pedir("r para repetir (se descarta esta), Enter para quedarsela, q para salir: ")
            if answer == "r":
                descartar(meta, args.output); continue
            hechas.append(meta)
            if answer == "q":
                return 1
            break
    return 0

def sesion(args) -> int:
    persona, voz = args.sesion, Voz(not args.sin_voz)
    plan = plan_sesion(args.series)
    pendientes = [p for p in plan if not ya_grabada(args.output, persona, p[1], p[0])]
    print(f"Sesion de {persona}: {len(plan)} grabaciones de {args.seconds:.0f} s, faltan {len(pendientes)}.")
    if not pendientes:
        print("Ya esta todo grabado para esta persona.")
        return 0
    connection = open_port(args.port)
    hechas = []
    try:
        result = recorrer(connection, args, pendientes, voz, hechas)
    except KeyboardInterrupt:
        result = 1
    finally:
        connection.close()
    total = sum(len(m["exported_files"]) for m in hechas)
    if result:
        print(f"\nSesion cortada ({len(hechas)} grabaciones nuevas). El mismo comando sigue desde donde quedo.")
        return result
    voz.decir("Sesion terminada. Gracias.", esperar=True)
    print(f"\nSesion de {persona} terminada: {len(hechas)} grabaciones nuevas, {total} segmentos para Edge Impulse.")
    return 0

def main(argv=None):
    args = arguments(argv)
    if args.sesion:
        return sesion(args)
    connection = open_port(args.port)
    try:
        meta = grabar_una(connection, args.label, args.persona, args.lado, args.serie, args.seconds,
                          args.output, notes=args.notes, reps=args.reps)
    finally:
        connection.close()
    return 0 if meta and meta["exported_files"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
