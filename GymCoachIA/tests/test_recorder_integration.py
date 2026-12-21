"""Exercise the real recorder through a simulated serial port, never real hardware."""
import csv
import importlib.util
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from dataset import LABELS, Frame
from grabar import plan_sesion, ya_grabada, missing_hint, aviso_voz

class SessionPlanTests(unittest.TestCase):
    def test_protocol_order_rotates_and_covers_everything(self):
        plan = plan_sesion()
        self.assertEqual(len({(s, l) for s, l, _, _ in plan}), 12)
        for serie in (1, 2, 3):
            self.assertEqual(sorted(l for s, l, _, _ in plan if s == serie), sorted(LABELS))
        self.assertEqual(len({next(l for s, l, _, _ in plan if s == serie) for serie in (1, 2, 3)}), 3)
        self.assertEqual({n for s, _, n, _ in plan if s == 2}, {"cerca", "lejos"})
        self.assertEqual([s for s, *_ in plan_sesion([3])], [3] * 4)

    def test_resume_skips_only_recordings_with_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary); (out / "raw").mkdir()
            def meta(name, serie, files):
                (out / "raw" / name).write_text(json.dumps(dict(participant="p1", series=serie, exported_files=files)))
            meta("curl.p1_der_s001_a.json", 1, ["x.csv"])
            meta("sentadilla.p1_der_s001_a.json", 1, [])
            self.assertTrue(ya_grabada(out, "p1", "curl", 1))
            self.assertFalse(ya_grabada(out, "p1", "curl", 2))
            self.assertFalse(ya_grabada(out, "p1", "sentadilla", 1))
            self.assertFalse(ya_grabada(out, "p10", "curl", 1))

    def test_missing_hint_names_the_joints(self):
        nan = float("nan")
        frames = [Frame(i, 1, (90, nan, 150, 10)) for i in range(5)]
        self.assertIn("tobillo", missing_hint(frames))
        self.assertEqual(missing_hint([Frame(1, 1, (90, 170, 150, 10))]), "")
        self.assertIn("nadie", missing_hint([Frame(1, -1, (nan,) * 4)]))

    def test_spoken_warning_only_when_most_frames_are_lost(self):
        nan = float("nan")
        good, no_arm = Frame(1, 1, (90, 170, 150, 10)), Frame(1, 1, (nan, 170, 150, 10))
        self.assertEqual(aviso_voz([good] * 5), "")
        self.assertEqual(aviso_voz([good, good, no_arm]), "")
        self.assertIn("brazo derecho", aviso_voz([no_arm, no_arm, good]))
        self.assertIn("pierna derecha", aviso_voz([Frame(1, 1, (90, nan, 150, 10))] * 3))
        self.assertIn("X", aviso_voz([Frame(1, -1, (nan,) * 4)] * 3))

@unittest.skipUnless(os.name == "posix" and importlib.util.find_spec("serial"), "POSIX pseudo-terminal and pyserial required")
class RecorderIntegrationTests(unittest.TestCase):
    def test_serial_to_raw_metadata_and_ei_csv(self):
        import pty
        master, slave = pty.openpty()
        port = os.ttyname(slave)
        stop = threading.Event()
        received = bytearray()

        def emulate_wio():
            streaming = False
            deadline = time.monotonic()
            timestamp = 1000
            while not stop.is_set():
                try:
                    ready, _, _ = select.select([master], [], [], 0.02)
                    if ready:
                        received.extend(os.read(master, 4096))
                        streaming = b"STREAM 1\n" in received and b"STREAM 0\n" not in received
                    now = time.monotonic()
                    if streaming and now >= deadline:
                        os.write(master, f"F,1,{timestamp},0,150,165,170,12\n".encode())
                        timestamp += 100
                        deadline = now + 0.1
                except OSError:
                    break

        worker = threading.Thread(target=emulate_wio, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / "data"
                result = subprocess.run([sys.executable, str(ROOT / "tools/grabar.py"),
                    "--port", port, "--label", "curl", "--persona", "synthetic_test",
                    "--lado", "izq", "--seconds", "2.6", "--output", str(output)],
                    capture_output=True, text=True, timeout=12)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                meta = json.loads(next((output / "raw").glob("*.json")).read_text())
                self.assertGreaterEqual(meta["valid_frames"], 20)
                self.assertEqual(meta["participant"], "synthetic_test")
                ei = next((output / "ei").glob("*.csv"))
                with ei.open(newline="") as f:
                    rows = list(csv.reader(f))
                self.assertEqual(rows[0], ["timestamp", "codo", "rodilla", "cadera", "torso"])
                self.assertEqual([int(r[0]) for r in rows[1:]], list(range(0, (len(rows) - 1) * 100, 100)))
                self.assertIn(b"SIDE LEFT\n", received)
        finally:
            stop.set(); worker.join(timeout=1)
            os.close(master); os.close(slave)

    def test_guided_session_records_every_label(self):
        import pty
        master, slave = pty.openpty()
        port = os.ttyname(slave)
        stop = threading.Event()
        commands = []

        def emulate_wio():
            buffer, streaming, deadline, timestamp = b"", False, time.monotonic(), 1000
            while not stop.is_set():
                try:
                    ready, _, _ = select.select([master], [], [], 0.02)
                    if ready:
                        buffer += os.read(master, 4096)
                        *lines, buffer = buffer.split(b"\n")
                        for line in lines:
                            commands.append(line)
                            if line.startswith(b"STREAM"):
                                streaming = line == b"STREAM 1"
                    now = time.monotonic()
                    if streaming and now >= deadline:
                        os.write(master, f"F,1,{timestamp},1,150,165,170,12\n".encode())
                        timestamp += 100
                        deadline = now + 0.1
                except OSError:
                    break

        worker = threading.Thread(target=emulate_wio, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / "data"
                # per recording: Enter to start, then the real reps (none asked for descanso)
                answers = "".join("\n" if label == "descanso" else "\n7\n" for _, label, _, _ in plan_sesion([1]))
                cmd = [sys.executable, str(ROOT / "tools/grabar.py"), "--port", port, "--sesion", "synthetic",
                       "--series", "1", "--seconds", "2.4", "--cuenta", "0", "--sin-voz", "--output", str(output)]
                result = subprocess.run(cmd, input=answers, capture_output=True, text=True, timeout=40)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                metas = [json.loads(p.read_text()) for p in (output / "raw").glob("*.json")]
                self.assertEqual(sorted(m["label"] for m in metas), sorted(LABELS))
                self.assertTrue(all(m["exported_files"] for m in metas))
                self.assertEqual({m["real_reps"] for m in metas if m["label"] != "descanso"}, {7})
                self.assertIn(b"SIDE RIGHT", commands)
                again = subprocess.run(cmd, input="", capture_output=True, text=True, timeout=10)
                self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
                self.assertIn("Ya esta todo grabado", again.stdout)
        finally:
            stop.set(); worker.join(timeout=1)
            os.close(master); os.close(slave)

if __name__ == "__main__":
    unittest.main()
