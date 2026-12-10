"""Threshold sweep over synthetic recordings (no hardware): it must find what fixes a known miss."""
import csv
import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import replay

def write(folder: Path, name: str, elbow, real=None):
    """A raw recording at ~3 fps (330 ms), side 1, standing still apart from the elbow."""
    raw = folder / f"{name}.csv"
    with raw.open("w", newline="") as f:
        w = csv.writer(f); w.writerow(("timestamp", "side", "codo", "rodilla", "cadera", "torso"))
        for i, e in enumerate(elbow):
            w.writerow((1000 + 330 * i, 1, f"{e:.1f}", "172", "170", "5"))
    raw.with_suffix(".json").write_text(json.dumps({"real_reps": real}))
    return raw

def curls(reps: int, low: float):
    """Hold straight, then reps of 4 s down to `low` and back, with a pause between."""
    out = [160.0] * 6
    for _ in range(reps):
        out += [160 - (160 - low) * math.sin(math.pi * k / 12) for k in range(13)] + [160.0] * 3
    return out

class SweepTests(unittest.TestCase):
    def test_sweep_raises_target_for_shallow_curls(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            files = [write(folder, "curl.p1_der_s001_x", curls(5, 100), real=5),
                     write(folder, "descanso.p1_der_s001_x", [160.0] * 60)]
            exe = replay.binary()
            base = replay.defaults()["curl"]
            curl = [(files[0], "curl", 5)]
            current = replay.score(exe, curl, "curl", base)
            self.assertEqual(current["good_error"], 5)  # 100 deg never reaches the 90 deg target
            fixed = replay.score(exe, curl, "curl", dict(base, target=105))
            self.assertEqual(fixed["good_error"], 0)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(replay.sweep(exe, files), 0)
            text = out.getvalue()
            self.assertIn("To apply #1", text)
            best = next(l for l in text.splitlines() if l.strip().startswith("#1"))
            self.assertGreaterEqual(float(best.split()[1]), 100)  # target column
            self.assertIn("sentadilla: no recordings with real reps", text)

if __name__ == "__main__":
    unittest.main()
