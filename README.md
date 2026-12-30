<div align="center">

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/TimeoutPhaseLens/actions/workflows/ci.yml)

<img src="assets/banner.svg" alt="TimeoutPhaseLens · On time overall. Slow on the server." width="100%">

**Audit request traces for deadline overruns and slow individual phases, even when the complete response arrives on time.**

[Interactive demo](#interactive-demo) · [Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

</div>

## One-minute demo

The request finishes in 150 ms under a 200 ms deadline. The server phase alone takes 100 ms, exceeding its 80 ms allowance by 20 ms. The result stays classified as an on-time response.

From the checkout with Python 3.11 or later

```bash
python timeoutphaselens.py examples/phase-limits.json --json
```

[Input](examples/phase-limits.json) → [Full report](examples/phase-limits.report.json) · `REVIEW` · exit `1`.

<img src="assets/concept.svg" alt="The request finishes in 150 of 200 ms. The server uses 100 of its 80 ms allowance, overrunning the phase budget by 20 ms." width="100%">

> Inspect the server stage first. The queue phase has a limit but no observation, so its duration is unknown.

<details>
<summary>Inspect the JSON example</summary>

Reported `summary`

```json
{"requests":1,"flagged":1,"deadline_exhausted":0,"early_timeout":0,"phase_overruns":1}
```

</details>

## Deadline status and phase limits

Use `phase_limits_ms` to set nonnegative durations for any of `queue`, `connection`, `server`, `response` and `client`. A measured duration must exceed its limit plus `tolerance_ms` to trigger review. The witness under `details.requests[].phase_overruns` gives the limit and the full excess. Unobserved phases appear in `unobserved_limits` and incur no assumed time.

`flagged` counts affected requests once. `phase_overruns` counts all breached limits. The original outcome category is independent. Only contiguous serial measurements are supported. Local overruns do not establish the cause of a timeout.

## Interactive demo

Open [demo/index.html](demo/index.html) locally. The **Phase limits** example loads first.

Change the server limit from 80 to 100 ms. At the boundary this phase passes. Queue time is still unknown.

<img src="assets/browser.png" alt="Separate the deadline of each request from its phase limits." width="100%">

## Why TimeoutPhaseLens?

- A deadline expires during a phase.
- A phase leaves an unexplained gap.
- A lower-level timeout fires early.

## How it works

Verify contiguous request phase timing (queue, connection, server, response, client), calculate per-phase budget use and locate the observed deadline crossing. Distinguish a declared timeout before the deadline from a measured exhaustion.

## Quick start

You can also open [demo/index.html](demo/index.html), choose any of the three examples or edit the JSON, then select **Analyze**.

Run the script directly from the checkout with **Python 3.11+**. The runtime uses only the standard library.

```bash
python timeoutphaselens.py examples/clean.json
python -m pip install .
timeoutphaselens examples/clean.json --json
```

The next command intentionally exits with code 1. Inspect the report to see why the example needs review.

```bash
timeoutphaselens examples/flagged.json
```

<img src="assets/demo.svg" alt="TimeoutPhaseLens terminal runs, clean.json exits 0 and flagged.json exits 1" width="100%">

## Integration

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from timeoutphaselens import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["requests"][0]["deadline_ms"] = 100
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "requests": 1,
  "flagged": 1,
  "deadline_exhausted": 0,
  "early_timeout": 0
}
```

### CI check

After installation, use a passing fixture for the job and save the JSON for inspection. Replace the path with your input to enforce the same check.

```bash
timeoutphaselens examples/clean.json --json > report.json
```

## Input and output

requests [{id,deadline_ms>0,outcome ok/timeout/error,phases:[{name,start_ms,end_ms}]}]. Ordered contiguous phases begin at zero; phase names unique, durations nonnegative. Optional tolerance_ms.

The table describes [clean.json](examples/clean.json) and [flagged.json](examples/flagged.json). Counts in parentheses give collection sizes. A dash marks an omitted field.

| Input field | clean | flagged |
| --- | --- | --- |
| `requests` | array (1) | array (1) |

The report contains `schema_version`, a boolean `ok`, measures in `summary` and supporting evidence in `details`.

| Summary field | clean | flagged |
| --- | --- | --- |
| `requests` | `1` | `1` |
| `flagged` | `0` | `1` |
| `deadline_exhausted` | `0` | `1` |
| `early_timeout` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## CLI reference

```text
timeoutphaselens [-h] [--version] [--json] input
```

Use `--json` for structured output, `--version` for the installed version and `-h` for help.

| Exit | Meaning |
| ---: | --- |
| 0 | The input passed the configured check. |
| 1 | A valid input needs review. Inspect `details`. |
| 2 | Usage or input error. Read stderr before retrying. |

## Scope and limits

Measured serial spans only, no overlapping spans or distributed clock inference. Deadline crossing is descriptive, not root-cause proof. Timeout outcome before deadline may be a lower-level timeout.

## Capture measured local phases

```python
from timeoutphaselens import PhaseCapture, analyze
from pathlib import Path

capture = PhaseCapture("request-1", deadline_ms=1000)
with capture.phase("queue"):
    items = list(range(1000))
with capture.phase("server"):
    result = sum(items)
record = capture.finish("ok")
print(analyze({"requests": [record]}, Path(".")))
```

The helper uses a monotonic nanosecond clock. Its boundaries attribute time since the previous phase end (including intervening overhead) to the next phase, so keep the phases adjacent. This sample runs only local computation.

## Related work

[OpenTelemetry traces](https://opentelemetry.io/docs/concepts/signals/traces/) support broader traces and spans. This tool focuses on a contiguous serial timing decomposition and one explicit deadline. Adapt exported spans only when the declared timing model applies.

## Development

<img src="assets/badges.svg" alt="Python 3.11+, standard library, v0.1.0, 0BSD" width="490">

The [workflow](.github/workflows/ci.yml) checks Python 3.11 and 3.12 on Linux, Windows and macOS. In a fresh environment, run these commands from the repository root in Bash.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[Tests](tests/) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Zero-Clause BSD (0BSD)](LICENSE)
