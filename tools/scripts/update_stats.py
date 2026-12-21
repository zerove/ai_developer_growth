"""项目统计单一事实来源：采集文档/案例/ADR/测试与质量门禁，同步 README 并记录趋势。

用法: python -m tools.scripts.update_stats [--check|--json|--skip-quality-gate]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X` 与 `python tools/scripts/X.py` 均由 _bootstrap 补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401


from tools.scripts._common import get_project_root  # noqa: E402
from tools.scripts._update_stats_helpers import count_test_defs  # noqa: E402

# 统计键 -> README 统计表行标签（行匹配规则: 含该标签文本）。
README_STATS_TABLE: dict[str, str] = {
    "core_docs": "📄 核心文档",
    "cases": "📚 实践案例",
    "adrs": "📋 架构决策",
    "tests": "🧪 测试用例",
}


def _tracked_files(root: Path, *paths: str) -> list[str] | None:
    """ADR-109 tracked 口径取数: git ls-files -z；git 失败/空输出返回 None 回退。"""
    result = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "ls-files", "-z", *paths],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode == 0 and result.stdout.strip():
        files = [p for p in result.stdout.split("\0") if p]
        # 异源回包 (如全量 mock 的 pytest 输出) 条目不以所查前缀开头 -> 回退文件系统
        if all(any(p == pre or p.startswith(pre + "/") for pre in paths) for p in files):
            return files
    return None


def count_docs(root: Path) -> int:
    """docs/ Markdown 数（ADR-109 tracked 口径，详见 _count_docs_filesystem 回退）。"""
    tracked = _tracked_files(root, "docs")
    if tracked is not None:
        return sum(1 for p in tracked if p.lower().endswith(".md"))
    return _count_docs_filesystem(root)


def _count_docs_filesystem(root: Path) -> int:
    """count_docs 的文件系统回退计数（git 不可用时）。"""
    return len(list((root / "docs").rglob("*.md")))


def _count_cases_filesystem(root: Path) -> int:
    """count_cases 的文件系统回退（docs/case-studies 优先、顶层兜底）。"""
    for d in [root / "docs" / "case-studies", root / "case-studies"]:
        if d.exists():
            return len(list(d.rglob("*.md")))
    return 0


def count_cases(root: Path) -> int:
    """实践案例数（ADR-109 tracked 口径，只计 .md；目录顺序与文件系统回退一致）。"""
    for d, rel in [
        (root / "docs" / "case-studies", "docs/case-studies"),
        (root / "case-studies", "case-studies"),
    ]:
        if not d.exists():
            continue
        tracked = _tracked_files(root, rel)
        if tracked is None:
            return _count_cases_filesystem(root)
        return sum(1 for p in tracked if p.lower().endswith(".md"))
    return 0


def _is_adr_file(name: str) -> bool:
    """ADR 文件名判定: 以 ADR- 开头且 .md 结尾（口径大小写对齐 tracked 实现）。"""
    return name.startswith("ADR-") and name.lower().endswith(".md")


def _count_adrs_filesystem(root: Path) -> int:
    """count_adrs 的文件系统回退计数（git 不可用时）。"""
    adr_dir = root / "docs" / "adr"
    if not adr_dir.exists():
        return 0
    return sum(1 for p in adr_dir.iterdir() if p.is_file() and _is_adr_file(p.name))


def count_adrs(root: Path) -> int:
    """docs/adr/ 下 ADR 记录数（ADR-109 tracked 口径，只计 ADR-*.md）。"""
    tracked = _tracked_files(root, "docs/adr")
    if tracked is not None:
        return sum(1 for p in tracked if _is_adr_file(Path(p).name))
    return _count_adrs_filesystem(root)


def count_tests(root: Path) -> int:
    """pytest 收集的测试用例数 (权威口径: 遵循 pytest.ini testpaths)。"""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=300,
    )
    match = re.search(r"(\d+) tests? collected", result.stdout)
    if match:
        return int(match.group(1))
    raise RuntimeError(f"无法从 pytest 输出解析测试数: {result.stdout[-200:]}")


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


def collect_all(root: Path) -> dict[str, int]:
    """采集全部统计指标。"""
    return {
        "core_docs": count_docs(root),
        "cases": count_cases(root),
        "adrs": count_adrs(root),
        "tests": count_tests(root),
        "test_defs": count_test_defs(root),
    }


def _read_readme_stats(readme: Path) -> dict[str, int | None]:
    """读取 README 统计表当前值; 缺失为 None。"""
    if not readme.exists():
        return {}
    content = readme.read_text(encoding="utf-8")
    current: dict[str, int | None] = {}
    for label in README_STATS_TABLE.values():
        match = re.search(rf"{re.escape(label)}\s*\|\s*(\d+)", content)
        current[label] = int(match.group(1)) if match else None
    return current


def sync_readme(readme: Path, stats: dict[str, int]) -> list[tuple[str, int | None, int]]:
    """将统计数据写回 README 统计表; 返回 (标签, 旧值, 新值) 变更列表。"""
    content = readme.read_text(encoding="utf-8")
    changes: list[tuple[str, int | None, int]] = []
    for key, label in README_STATS_TABLE.items():
        new_value = stats[key]
        pattern = rf"({re.escape(label)}\s*\|\s*)(\d+)"
        match = re.search(pattern, content)
        if match:
            old_value = int(match.group(2))
            if old_value != new_value:
                content = re.sub(pattern, rf"\g<1>{new_value}", content)
                changes.append((label, old_value, new_value))
        else:
            changes.append((label, None, new_value))

    readme.write_text(content, encoding="utf-8")
    return changes


def append_history(history_file: Path, stats: dict[str, int | float]) -> None:
    """追加一条统计快照到趋势历史文件（值支持 int 与 pass_rate 的 float）。"""
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), **stats}
    history_file.parent.mkdir(parents=True, exist_ok=True)
    with open(history_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _find_drift(readme: Path, stats: dict[str, int]) -> list[str]:
    """对比 README 统计表与实测值，返回漂移描述列表。"""
    current = _read_readme_stats(readme)
    drift: list[str] = []
    for key, label in README_STATS_TABLE.items():
        documented = current.get(label)
        actual = stats[key]
        if documented != actual:
            drift.append(f"{label}: 文档 {documented} vs 实际 {actual}")
    return drift


def _record_trend(root: Path, stats: dict[str, int], skip_gate: bool) -> None:
    """写入趋势快照；门禁未跳过且采集成功时追加门禁指标。"""
    append_history(root / ".quality-trends" / "stats_history.jsonl", {**stats})
    gate = None if skip_gate else collect_quality_gate(root)
    if gate:
        append_history(root / ".quality-trends" / "stats_history.jsonl", gate)
    suffix = f" + 门禁 {gate}" if gate else ""
    print(f"📈 趋势快照已记录: {stats}{suffix}")


def _check_stats_history_freshness(root: Path, warn_days: int = 30) -> list[str]:
    """stats_history 最新条目停更软告警（警告不拦截）。"""
    history_file = root / ".quality-trends" / "stats_history.jsonl"
    if not history_file.exists():
        return []
    newest: datetime | None = None
    try:
        for line in history_file.read_text(encoding="utf-8").splitlines():
            try:
                ts = json.loads(line).get("timestamp") if line.strip() else None
                parsed = datetime.fromisoformat(ts) if isinstance(ts, str) else None
            except (json.JSONDecodeError, ValueError):
                continue
            if parsed is not None and (newest is None or parsed > newest):
                newest = parsed
    except OSError:
        return []
    if newest is None:
        return []
    days = (datetime.now(timezone.utc) - newest).days
    if days > warn_days:
        stamp = newest.strftime("%Y-%m-%d %H:%M")
        return [f"⚠️ stats_history 已 {days} 天未更新（最新 {stamp}），建议：python -m tools.scripts.update_stats"]
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="项目统计单一事实来源同步")
    parser.add_argument("--check", action="store_true", help="仅检查不一致, 有漂移时退出码 1 (CI 模式)")
    parser.add_argument("--json", dest="as_json", action="store_true", help="JSON 输出统计结果")
    parser.add_argument("--skip-quality-gate", action="store_true", help="跳过质量门禁采集 (避免嵌套全量检查耗时)")
    args = parser.parse_args()

    root = get_project_root()
    stats = collect_all(root)

    if args.as_json:  # --skip-quality-gate 对 JSON 模式同样生效
        gate = None if args.skip_quality_gate else collect_quality_gate(root)
        merged: dict[str, int | float] = {**stats, **(gate or {})}
        print(json.dumps(merged, indent=2, ensure_ascii=False))
        return 0

    readme = root / "README.md"

    if args.check:
        drift = _find_drift(readme, stats)
        for warning in _check_stats_history_freshness(root):
            print(warning)
        if drift:
            print("❌ README 统计与实际不一致:")
            for d in drift:
                print(f"   - {d}")
            print("修复: 本地运行 python -m tools.scripts.update_stats 后提交")
            return 1
        print("✅ README 统计与实际一致")
        print(f"   - 测试口径: pytest collected={stats['tests']}, def test_={stats['test_defs']}")
        return 0

    changes = sync_readme(readme, stats)
    if changes:
        print("🔄 README 统计已更新:")
        for label, old, new in changes:
            print(f"   - {label}: {old} -> {new}")
    else:
        print("✅ README 统计已是最新")

    print(f"ℹ️  测试口径: pytest collected={stats['tests']}, def test_={stats['test_defs']}")
    _record_trend(root, stats, args.skip_quality_gate)
    return 0


if __name__ == "__main__":
    sys.exit(main())
