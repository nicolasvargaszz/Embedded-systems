"""Panel logic that does not need the Wio: the pre-demo check."""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

@unittest.skipUnless(importlib.util.find_spec("serial"), "pyserial required")
class ChequeoTests(unittest.TestCase):
    def setUp(self):
        import panel
        self.evaluar = panel.evaluar_chequeo

    def frames(self, n, full=True, step=330):
        knee = "165.0" if full else "nan"
        return [f"F,1,{1000 + i * step},1,150.0,{knee},170.0,10.0" for i in range(n)]

    def test_everything_ok(self):
        lines = ["# GymCoachIA v2 build=Dec 10 2026 21:00:00 ei=1137615/4 servo=0", "# vision_error=0 queue=0",
                 "# mode idle exercise=curl good=0 bad=0 goal=10", *self.frames(30),
                 "# ei curl=0.05 sentadilla=0.02 extension=0.01 descanso=0.92"]
        result = self.evaluar(lines)
        self.assertTrue(all(ok for ok, _ in result), result)
        self.assertTrue(any("mostly descanso" in t for _, t in result))

    def test_problems_are_named(self):
        lines = ["# GymCoachIA v2 build=x ei=0 servo=0", "# vision_error=4 queue=0", *self.frames(10, full=False, step=900)]
        failed = " | ".join(t for ok, t in self.evaluar(lines) if not ok)
        for words in ("--ei", "Vision AI error 4", "fps", "feet in frame", "No EI predictions"):
            self.assertIn(words, failed)

    def test_old_firmware_without_version(self):
        result = self.evaluar(["# vision_error=0 queue=0", *self.frames(30)])
        self.assertFalse(result[0][0])
        self.assertIn("old firmware", result[0][1])

if __name__ == "__main__":
    unittest.main()
