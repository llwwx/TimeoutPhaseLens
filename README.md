# TimeoutPhaseLens

**Attribute deadline exhaustion to measured serial phases without conflating errors.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Interactive local demo

Open [demo/index.html](demo/index.html) directly in a browser and modify inputs. All processing is local; the branch browser demo restricts identifiers to ASCII for portable ordering.

![Actual browser demo](assets/browser.png)

## Why

Verify contiguous request phase timing (queue, connection, server, response, client), calculate per-phase budget use and locate the observed deadline crossing. Distinguish a declared timeout before the deadline from a measured exhaustion.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
timeoutphaselens examples/clean.json
timeoutphaselens examples/flagged.json --json
```

Or run without installing: `python timeoutphaselens.py examples/clean.json`.

## Input contract

requests [{id,deadline_ms>0,outcome ok/timeout/error,phases:[{name,start_ms,end_ms}]}]. Ordered contiguous phases begin at zero; phase names unique, durations nonnegative. Optional tolerance_ms. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from timeoutphaselens import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
requests: 1
flagged: 0
deadline_exhausted: 0
early_timeout: 0
exit: 0
```
### Flagged fixture

```text
requests: 1
flagged: 1
deadline_exhausted: 1
early_timeout: 0
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Limits

Measured serial spans only, no overlapping spans or distributed clock inference. Deadline crossing is descriptive, not root-cause proof. Timeout outcome before deadline may be a lower-level timeout.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.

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
