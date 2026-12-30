"""Attribute deadline exhaustion to measured serial phases without conflating errors."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from contextlib import contextmanager
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"number out of range: {value}")
    return parsed


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "TimeoutPhaseLens"
TAGLINE = "Attribute deadline exhaustion to measured serial phases without conflating errors."


class PhaseCapture:
    """Local monotonic serial-phase telemetry; no network activity."""

    def __init__(self, request_id, deadline_ms, clock=time.perf_counter_ns):
        if not isinstance(request_id, str) or not request_id:
            raise ValueError("invalid ID")
        self.request_id = request_id
        self.deadline_ms = num(deadline_ms)
        if self.deadline_ms <= 0:
            raise ValueError("invalid deadline")
        self.clock = clock
        self.origin = clock()
        self.last = 0.0
        self.phases = []
        self.active = False
        self.finished = False

    @contextmanager
    def phase(self, name):
        if (
            self.active
            or self.finished
            or name not in ("queue", "connection", "server", "response", "client")
            or any(x["name"] == name for x in self.phases)
        ):
            raise ValueError("invalid phase transition")
        self.active = True
        try:
            yield
        finally:
            end = (self.clock() - self.origin) / 1_000_000
            self.phases.append({"name": name, "start_ms": self.last, "end_ms": end})
            self.last = end
            self.active = False

    def finish(self, outcome):
        if (
            self.active
            or self.finished
            or not self.phases
            or outcome not in ("ok", "timeout", "error")
        ):
            raise ValueError("invalid completion")
        self.finished = True
        return {
            "id": self.request_id,
            "deadline_ms": self.deadline_ms,
            "outcome": outcome,
            "phases": list(self.phases),
        }


def analyze(data, base_dir):
    tol = num(data.get("tolerance_ms", 1e-6))
    if tol < 0:
        raise ValueError("invalid tolerance")
    seen = set()
    out = []
    bad = 0
    counts = {}
    names = ("queue", "connection", "server", "response", "client")
    limits = {}
    breaches = 0
    if "phase_limits_ms" in data:
        limits = data["phase_limits_ms"]
        if not isinstance(limits, dict) or not limits or limits.keys() - set(names):
            raise ValueError("phase_limits_ms must map known phases to durations")
        limits = {k: num(value) for k, value in limits.items()}
        if any(value < 0 for value in limits.values()):
            raise ValueError("negative phase limit")
    for r in rows(data, "requests"):
        k = r["id"]
        deadline = num(r["deadline_ms"])
        outcome = r["outcome"]
        ph = rows(r, "phases")
        if (
            not isinstance(k, str)
            or not k
            or k in seen
            or deadline <= 0
            or outcome not in ("ok", "timeout", "error")
            or not ph
        ):
            raise ValueError("invalid request")
        seen.add(k)
        last = 0
        used = set()
        cross = None
        parts = []
        for x in ph:
            n = x["name"]
            a = num(x["start_ms"])
            b = num(x["end_ms"])
            if n not in names or n in used or b < a or a < 0 or abs(a - last) > tol:
                raise ValueError("invalid or noncontiguous phase")
            used.add(n)
            last = b
            parts.append(
                {"phase": n, "duration_ms": b - a, "fraction_of_deadline": (b - a) / deadline}
            )
            if cross is None and a < deadline <= b:
                cross = n
        if outcome == "timeout":
            category = "deadline_exhausted" if last + tol >= deadline else "early_timeout"
        elif outcome == "ok":
            category = "late_success" if last > deadline + tol else "within_deadline"
        else:
            category = "other_error"
        excess = []
        for part in parts:
            name = part["phase"]
            if name in limits and part["duration_ms"] > limits[name] + tol:
                excess.append(
                    {
                        "phase": name,
                        "limit_ms": limits[name],
                        "over_by_ms": part["duration_ms"] - limits[name],
                    }
                )
        breaches += len(excess)
        count = category != "within_deadline" or bool(excess)
        bad += count
        counts[category] = counts.get(category, 0) + 1
        out.append(
            {
                "id": k,
                "category": category,
                "elapsed_ms": last,
                "crossing_phase": cross,
                "phases": parts,
            }
        )
        if limits:
            out[-1]["phase_overruns"] = excess
            out[-1]["unobserved_limits"] = sorted(limits.keys() - used)
    if not out:
        raise ValueError("need requests")
    result = report(
        not bad,
        {
            "requests": len(out),
            "flagged": bad,
            "deadline_exhausted": counts.get("deadline_exhausted", 0),
            "early_timeout": counts.get("early_timeout", 0),
        },
        {"categories": counts, "requests": out},
    )
    if limits:
        result["summary"]["phase_overruns"] = breaches
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
            parse_float=_finite_float,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
