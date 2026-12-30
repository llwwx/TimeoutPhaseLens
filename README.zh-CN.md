<div align="center">

[English](README.md) · **简体中文** · [持续集成](https://github.com/llwwx/TimeoutPhaseLens/actions/workflows/ci.yml)

<img src="assets/banner.zh-CN.svg" alt="TimeoutPhaseLens · 请求按时完成，服务端阶段却超时" width="100%">

**核对请求追踪中的整体截止时间与分阶段耗时，定位按时返回的请求里超限的具体阶段。**

[交互演示](#交互演示) · [快速开始](#快速开始) · [集成示例](#集成示例) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [开发验证](#开发验证)

</div>

## 一分钟试跑

请求总耗时 150 毫秒，低于 200 毫秒期限。服务端阶段耗时 100 毫秒，超过 80 毫秒预算 20 毫秒。原始分类依然是按时完成。

在仓库根目录用 Python 3.11 或更高版本运行

```bash
python timeoutphaselens.py examples/phase-limits.json --json
```

[输入](examples/phase-limits.json) → [完整报告](examples/phase-limits.report.json)，`REVIEW`，退出码 `1`。

<img src="assets/concept.zh-CN.svg" alt="请求总耗时 150 毫秒，低于 200 毫秒截止时间。服务端耗时 100 毫秒，超过 80 毫秒限额 20 毫秒。" width="100%">

> 优先查看服务端阶段。队列阶段配置了上限却没有观测值，无法确认实际耗时。

<details>
<summary>查看 JSON 示例</summary>

报告中的 `summary`

```json
{"requests":1,"flagged":1,"deadline_exhausted":0,"early_timeout":0,"phase_overruns":1}
```

</details>

## 总期限与分阶段预算

在 `phase_limits_ms` 中为 `queue`、`connection`、`server`、`response`、`client` 的任意阶段设置非负时长。测量值大于上限加 `tolerance_ms` 才触发复核。`details.requests[].phase_overruns` 给出上限与完整超出量。没有记录的阶段列入 `unobserved_limits`，不推算其耗时。

`flagged` 按受影响请求去重，`phase_overruns` 统计所有超限项。原有结果分类独立保留。只支持连续串行计时，阶段超限本身不能证明超时原因。

## 交互演示

在本地打开 [demo/index.html](demo/index.html)，点击右上角的 **简体中文**。页面默认载入 **阶段限额** 样例。

把服务端限额从 80 毫秒改成 100 毫秒。恰好达到上限时通过，队列耗时仍然未知。

<img src="assets/browser.png" alt="把请求的整体截止时间和各阶段的耗时上限分开核对。" width="100%">

## 为什么用 TimeoutPhaseLens

- 阶段内超过截止时间。
- 阶段之间存在未解释的空档。
- 下层超时提前触发。

## 工作原理

先核对排队、连接、服务端、响应和客户端各阶段的计时是否连续，再计算各阶段的预算占用并定位跨过截止时间的阶段。区分提前报告超时与实测总时长耗尽预算。

## 快速开始

也可以打开 [demo/index.html](demo/index.html)，切换到中文后任选三组样例之一，或编辑 JSON 并点击 **重新分析**。

在仓库根目录使用 **Python 3.11 或更高版本** 即可运行，只需标准库。

```bash
python timeoutphaselens.py examples/clean.json
python -m pip install .
timeoutphaselens examples/clean.json --json
```

下一条命令预期返回退出码 1。查看报告即可定位触发复核的原因。

```bash
timeoutphaselens examples/flagged.json
```

<img src="assets/demo.zh-CN.svg" alt="TimeoutPhaseLens 终端实录，clean.json 退出码 0，flagged.json 退出码 1" width="100%">

## 集成示例

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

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

预期摘要

```json
{
  "requests": 1,
  "flagged": 1,
  "deadline_exhausted": 0,
  "early_timeout": 0
}
```

### 持续集成检查

安装后可在流水线中运行通过样例并保存 JSON 报告。将输入路径换成自己的文件即可执行相同检查。

```bash
timeoutphaselens examples/clean.json --json > report.json
```

## 输入与输出

`requests` 的每项包含 `id`、正数 `deadline_ms`、结果 `outcome`（`ok`、`timeout` 或 `error`）和阶段列表 `phases`。各阶段的 `name` 不重复，`start_ms` 和 `end_ms` 从零起连续记录，时长不得为负。可用 `tolerance_ms` 设置时间容差。

下表列出 [clean.json](examples/clean.json) 和 [flagged.json](examples/flagged.json) 的字段。括号内为集合大小，横线表示该样例未提供此字段。

| 输入字段 | clean | flagged |
| --- | --- | --- |
| `requests` | 数组 (1) | 数组 (1) |

报告包含版本 `schema_version`、布尔判定 `ok`、摘要 `summary` 和明细 `details`。以下为两份样例的实测摘要。

| 摘要字段 | clean | flagged |
| --- | --- | --- |
| `requests` | `1` | `1` |
| `flagged` | `0` | `1` |
| `deadline_exhausted` | `0` | `1` |
| `early_timeout` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## 命令行参考

```text
timeoutphaselens [-h] [--version] [--json] input
```

使用 `--json` 输出结构化报告，`--version` 查看版本，`-h` 显示帮助。

| 退出码 | 含义 |
| ---: | --- |
| 0 | 输入通过了所配置的检查。 |
| 1 | 输入有效，检查结果需要复核。请查看 `details`。 |
| 2 | 命令或输入有误。请查看标准错误流后再试。 |

## 适用范围与限制

只适用连续串行阶段，不处理重叠区间或分布式时钟校准。跨过截止时间的位置无法直接证明根因。早于总期限的超时可能来自底层组件。

## 采集本地阶段耗时

以下示例只运行本地计算。辅助类使用单调纳秒时钟，将上一个阶段结束后到当前阶段结束之间的时间全部计入当前阶段，包括两个阶段之间的额外开销。因此各阶段应尽量紧邻。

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

## 相关工作

[OpenTelemetry 链路追踪](https://opentelemetry.io/docs/concepts/signals/traces/)可以描述多个跨度（span）及其关系。TimeoutPhaseLens 以单个请求的截止时间和连续串行阶段为基础。只有导出的跨度满足这一计时模型时，才适合转换为本工具的输入。

## 开发验证

<img src="assets/badges.zh-CN.svg" alt="Python 3.11+，仅用标准库，版本 0.1.0，0BSD" width="490">

仓库的[工作流](.github/workflows/ci.yml)覆盖 Linux、Windows、macOS 和 Python 3.11、3.12。可在干净的环境中从仓库根目录用 Bash 复核。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[测试](tests/) · [贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 许可证

[Zero-Clause BSD (0BSD)](LICENSE)
