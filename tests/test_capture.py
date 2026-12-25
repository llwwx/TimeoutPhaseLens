import unittest
from pathlib import Path

from timeoutphaselens import PhaseCapture, analyze


class CaptureTest(unittest.TestCase):
    def test_deterministic_clock(self):
        it = iter([0, 20_000_000, 100_000_000])
        capture = PhaseCapture("x", 100, clock=lambda: next(it))
        with capture.phase("connection"):
            pass
        with capture.phase("server"):
            pass
        r = analyze({"requests": [capture.finish("timeout")]}, Path("."))
        self.assertEqual(r["details"]["requests"][0]["crossing_phase"], "server")

    def test_real_local_operations(self):
        capture = PhaseCapture("actual", 1e6)
        with capture.phase("queue"):
            queue = list(range(500))
        with capture.phase("server"):
            total = sum(queue)
        self.assertEqual(total, 124750)
        self.assertTrue(analyze({"requests": [capture.finish("ok")]}, Path("."))["ok"])
