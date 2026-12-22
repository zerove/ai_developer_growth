"""local_ci_mirror 分组与输出辅助（拆分以满足文件行数门禁）。"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

GATE_GROUPS = {
    "core": ("lint", "format", "typecheck", "test", "quality-gate", "baseline", "governance-audit"),
    "docs": ("docs-validate", "link-audit", "case-study", "tool-matrix", "agent-validation", "docs-index"),
    "security": ("secret-scan", "sbom", "dep-graph", "semantic-graph", "arch-guard"),
    "ops": ("ci-heartbeat",),
}


def _git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()  # noqa: S603,S607
    except (OSError, subprocess.SubprocessError):
        return ""


def append_trend(path: Path, summary: dict[str, Any], results: list[Any]) -> None:
    """追加本地 CI 镜像耗时趋势（JSONL）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sha": _git_sha(),
        **summary,
        "durations": {r.name: round(r.duration, 2) for r in results},
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def print_text(results: list[Any], summary: dict[str, Any]) -> None:
    """文本报告：逐项状态 + 汇总。"""
    icons = {"passed": "✅", "failed": "❌", "skipped": "⏭️ "}
    for result in results:
        icon = icons.get(result.status, "?")
        if result.optional and result.status != "passed":
            icon = "⚠️ "
        suffix = " (仅告警)" if result.optional else ""
        print(f"{icon} {result.name:<20} {result.duration:6.1f}s  {result.detail}{suffix}")
    print(
        f"\n汇总: 通过 {summary['passed']}/{summary['total']}，失败 {summary['failed']}，"
        f"跳过 {summary['skipped']}（跳过项未被执行，不等于通过）"
    )
    failures = [r for r in results if r.status == "failed" and not r.optional and r.command]
    if failures:
        print("\n失败复现命令:")
        for result in failures[:5]:
            print(f"  - {result.name}: {' '.join(result.command)}")


def load_trend_rows(path: Path) -> list[dict[str, Any]]:
    """读取趋势 JSONL（坏行跳过）。"""
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def trend_delta_hint(path: Path, results: list[Any]) -> list[str]:
    """生成与上次趋势的对比提示（最慢 3 项 + 同 gate 耗时变化）。"""
    rows = load_trend_rows(path)
    if not rows:
        return []
    prev = rows[-1].get("durations", {})
    if not isinstance(prev, dict):
        prev = {}
    current = {r.name: round(r.duration, 2) for r in results if r.status in {"passed", "failed"}}
    slowest = sorted(current.items(), key=lambda x: x[1], reverse=True)[:3]
    hints = ["趋势对比（相对上次记录）:"]
    for name, sec in slowest:
        old = prev.get(name)
        if isinstance(old, (int, float)):
            delta = sec - float(old)
            sign = "+" if delta >= 0 else ""
            hints.append(f"  - {name}: {sec:.1f}s ({sign}{delta:.1f}s)")
        else:
            hints.append(f"  - {name}: {sec:.1f}s (new)")
    return hints
