"""Regression cases for phase limits."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import timeoutphaselens as tool

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def load(name="phase-limits"):
    return json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf8"))


def check(**changes):
    return tool.analyze({**load(), **changes}, EXAMPLES)


class PhaseLimitsTest(unittest.TestCase):
    def test_example_and_cli(self):
        payload = load()
        expected = load("phase-limits.report")
        self.assertEqual(tool.analyze(payload, EXAMPLES), expected)
        self.assertEqual(payload, load())
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(tool.main([str(EXAMPLES / "phase-limits.json"), "--json"]), 1)
        self.assertEqual(json.loads(output.getvalue()), expected)

    def test_unrepresentable_input(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for invalid in ("1e999", "[" * 10000 + "0" + "]" * 10000):
                path.write_text(
                    json.dumps(load())[:-1] + ', "extra":' + invalid + "}", encoding="utf8"
                )
                stderr, stdout = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    self.assertEqual(tool.main([str(path), "--json"]), 2)
                self.assertFalse(stdout.getvalue())
                self.assertIn("input error:", stderr.getvalue())

    def test_local_overrun_and_unobserved_phase(self):
        result = check()
        row = result["details"]["requests"][0]
        self.assertEqual(row["category"], "within_deadline")
        self.assertEqual(row["unobserved_limits"], ["queue"])
        self.assertEqual(
            row["phase_overruns"], [{"phase": "server", "limit_ms": 80, "over_by_ms": 20}]
        )

    def test_one_request_multiple_limits(self):
        result = check(phase_limits_ms={"server": 0, "connection": 1})
        self.assertEqual(result["summary"]["flagged"], 1)
        self.assertEqual(result["summary"]["phase_overruns"], 2)

    def test_tolerance_and_missing_measurement(self):
        self.assertTrue(check(tolerance_ms=1, phase_limits_ms={"server": 99, "client": 0})["ok"])
        self.assertFalse(check(tolerance_ms=0.5, phase_limits_ms={"server": 99})["ok"])

    def test_invalid_limits(self):
        for bad in ({}, None, {"unknown": 1}, {"queue": -1}, {"server": True}):
            with self.assertRaises(ValueError):
                check(phase_limits_ms=bad)
