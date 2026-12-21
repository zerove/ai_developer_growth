"""update_stats 的辅助统计函数（拆分以满足文件行数门禁）。"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def count_test_defs(root: Path) -> int:
    """统计测试函数定义数（`def test_`），与 CONSTRAINTS.md 基线口径一致。"""
    total = 0
    for name in ("tests", "ai-dev-framework/tests"):
        base = root / name
        if not base.exists():
            continue
        for path in base.rglob("test_*.py"):
            try:
                total += len(re.findall(r"^\s*def test_", path.read_text(encoding="utf-8"), re.MULTILINE))
            except OSError:
                continue
    return total


def read_test_defs_baseline(constraints: Path) -> int | None:
    """读取 CONSTRAINTS.md 中 def test_ 基线。"""
    if not constraints.exists():
        return None
    match = re.search(
        r"\|\s*测试函数数\s*\|\s*(\d+)（[^|]*def test_[^|]*）\s*\|",
        constraints.read_text(encoding="utf-8"),
    )
    return int(match.group(1)) if match else None


def check_test_defs_baseline(root: Path, stats: dict[str, int]) -> list[str]:
    """对比 CONSTRAINTS def test_ 基线与实际值。"""
    baseline = read_test_defs_baseline(root / "CONSTRAINTS.md")
    actual = stats.get("test_defs")
    if baseline is None or actual is None:
        return []
    if actual < baseline:
        return [f"def test_ 基线回退: CONSTRAINTS {baseline} vs 实际 {actual}（禁止减少）"]
    if actual > baseline:
        return [f"def test_ 基线漂移: CONSTRAINTS {baseline} vs 实际 {actual}（请同步更新 CONSTRAINTS.md）"]
    return []


def check_stats_history_freshness(root: Path, warn_days: int = 30) -> list[str]:
    """stats_history.jsonl 超过 max_age_days 未更新时返回告警。"""
    history = root / ".quality-trends" / "stats_history.jsonl"
    if not history.exists():
        return []
    last: dict[str, object] | None = None
    for line in history.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                last = json.loads(line)
            except json.JSONDecodeError:
                continue
    if not last or "timestamp" not in last:
        return []
    try:
        newest = datetime.fromisoformat(str(last["timestamp"]))
    except ValueError:
        return []
    age = datetime.now(timezone.utc) - newest
    if age.days > warn_days:
        stamp = newest.strftime("%Y-%m-%d %H:%M")
        return [f"⚠️ stats_history 已 {age.days} 天未更新（最新 {stamp}），建议：python -m tools.scripts.update_stats"]
    return []


def collect_quality_gate(root: Path) -> dict[str, int | float] | None:
    """F 项: quality-gate --full 的 summary；不可用时 None（门禁失败值本身是趋势数据）。"""
    hooks_runner = root / "tools" / "scripts" / "hooks_runner.py"
    if not hooks_runner.exists():
        return None
    try:
        result = subprocess.run(
            [sys.executable, str(hooks_runner), "quality-gate", "--full", "--format", "json"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=600,
        )
        summary = json.loads(result.stdout)["summary"]
        total = int(summary["total_files"])
        passed = int(summary["passed"])
        return {
            "gate_failed": int(summary["failed"]),
            "gate_issues": int(summary["total_issues"]),
            "gate_baseline_exempt": int(summary.get("baseline_exempt", 0)),
            "gate_pass_rate": round(passed / total * 100) if total else 0,
        }
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(f"⚠️  quality-gate 采集失败, 本次跳过 ({type(exc).__name__})")
        return None
