"""hooks_runner 基线校验域（拆分自 hooks_runner，P2#2）。

函数体由 AST 段落逐字搬移；同域兄弟调用经门面解析（保住
测试对 ``_count_current_issues`` 等门面属性的替换面）。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.scripts._hooks_runner_resolver import _facade


def _baseline_file_for(path: Path, explicit: Path | None) -> Path:
    """解析基线文件路径（显式参数优先，否则项目根目录默认值）。"""
    if explicit is not None:
        return explicit
    return path.resolve() / ".jcode" / "baseline.json"


def _handle_baseline_validate(args: argparse.Namespace) -> int:
    """基线结构校验（快速，供 CI 与本地使用）。"""
    from tools.scripts.hooks.domain_checks import validate_baseline_structure

    baseline_file = _facade()._baseline_file_for(Path("."), args.file)
    ok, desc = validate_baseline_structure(baseline_file)
    print(("✅" if ok else "❌") + " " + desc)
    return 0 if ok else 1


def _count_current_issues(project_root: Path) -> dict[str, dict[str, int]]:
    """用与 run_quality_gate(full=True) 相同的规则重算当前问题计数（不写基线）。"""
    from tools.scripts.ai_quality_gate import check_file
    from tools.scripts.hooks import domain_checks as dc
    from tools.scripts.hooks.baseline import _filter_file_line_issues
    from tools.scripts.validate_language_rules import detect_language_from_file

    # 与 run_quality_gate(full=True) 的 checks 列表严格一致，否则重算会误报
    file_checks = ["annotation", "security", "type", "error", "structure", "language_rules"]
    counts: dict[str, dict[str, int]] = {}
    for filepath in dc._collect_checkable_files(project_root):  # noqa: SLF001 - 同包内复用
        if not detect_language_from_file(filepath):
            continue
        # 与 run_quality_gate 一致: 测试文件只做标注检查
        effective = ["annotation"] if "tests" in filepath.parts else file_checks
        result = check_file(filepath, effective)
        issue_counts = dc._count_issues(_filter_file_line_issues(filepath, result["issues"]))  # noqa: SLF001 - 同包内复用
        if issue_counts:
            counts[str(filepath)] = issue_counts
    return counts


def _compare_baseline_with_current(
    baseline_counts: dict[str, dict[str, int]],
    current: dict[str, dict[str, int]],
) -> list[str]:
    """逐文件对比基线与重算结果，返回不一致描述列表。"""
    problems: list[str] = []
    all_files = set(baseline_counts) | set(current)
    for filepath in sorted(all_files):
        b_counts = baseline_counts.get(filepath, {})
        c_counts = current.get(filepath, {})
        for key in set(b_counts) | set(c_counts):
            b, c = b_counts.get(key, 0), c_counts.get(key, 0)
            if c > b:
                problems.append(f"{filepath}: {key} 实际 {c} > 基线 {b}（新增存量未入基线）")
            elif b > c:
                problems.append(f"{filepath}: {key} 基线 {b} > 实际 {c}（基线过松，应刷新）")
    return problems


def _handle_baseline_recompute(args: argparse.Namespace) -> int:
    """重算当前问题数并与基线对比（CI 防篡改校验）。

    - 基线计数 < 重算计数: 存量问题增加但基线未更新 → 失败
      （正常开发中这会被棘轮拦截，此处兜底防绕过）
    - 基线计数 > 重算计数: 基线过松 → 失败（防止人为放宽）
    """
    from tools.scripts.hooks.domain_checks import validate_baseline_structure

    baseline_file = _facade()._baseline_file_for(Path("."), args.file)

    ok, desc = validate_baseline_structure(baseline_file)
    if not ok:
        print(f"❌ 基线校验失败: {desc}")
        return 1

    data = json.loads(baseline_file.read_text(encoding="utf-8"))
    baseline_counts: dict[str, dict[str, int]] = data["files"]

    # 注意: 必须用相对路径收集（与本地 quality-gate --full 生成基线时的键一致），
    # 绝对路径会导致与基线条目全部错位
    current = _facade()._count_current_issues(args.path)

    baseline_total = sum(sum(c.values()) for c in baseline_counts.values())
    current_total = sum(sum(c.values()) for c in current.values())
    print(f"   基线存量: {baseline_total} ({len(baseline_counts)} 文件)")
    print(f"   当前实际: {current_total} ({len(current)} 文件)")

    problems = _facade()._compare_baseline_with_current(baseline_counts, current)

    if problems:
        print(f"\n❌ 基线与现状不一致 ({len(problems)} 处):")
        for p in problems[:20]:
            print(f"   - {p}")
        if len(problems) > 20:
            print(f"   ... 共 {len(problems)} 处")
        print("\n修复: 本地运行 quality-gate --full 刷新基线后提交")
        return 1

    print("\n✅ 基线与代码现状一致")
    return 0
