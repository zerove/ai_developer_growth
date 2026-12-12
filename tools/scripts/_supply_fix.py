"""supply_runner 自动修复域真源（ADR-103）：检查收集、编排器构建与修复输出。

由门面 supply_runner.py 再导出全部符号；patch 面调用经门面解析（见
ADR-103 决策 2），本模块内普通全局引用为未替换时的等价路径。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.scripts._supply_resolver import _resolve_attr
from tools.scripts.auto_fix import AutoFixOrchestrator, FixResult, FixSafetyLevel, FixStrategy
from tools.scripts.rules_engine.models import CheckResult


def _collect_check_results(target_path: Path, jobs: int) -> list[CheckResult]:
    """对单文件或目录执行规则检查, 收集结果。"""
    from tools.scripts.language_registry import EXTENSION_MAP, Language
    from tools.scripts.rules_engine.checker import check_directory, check_file

    if target_path.is_file():
        ext = target_path.suffix
        lang = EXTENSION_MAP.get(ext, Language.PYTHON)
        return [check_file(target_path, None, lang, semantic=False, run_linters=True)]
    return check_directory(target_path, jobs=jobs, semantic=False)


def _build_fix_orchestrator(args: argparse.Namespace) -> AutoFixOrchestrator:
    """按命令行参数配置修复编排器。"""
    from tools.scripts.auto_fix import create_default_orchestrator

    orchestrator = create_default_orchestrator()
    orchestrator.strategy = FixStrategy(args.strategy)
    orchestrator.safety_level = FixSafetyLevel(args.safety)
    orchestrator.max_fixes_per_file = args.max_per_file
    orchestrator.backup = not args.no_backup
    orchestrator.run_tests_after = args.run_tests
    orchestrator.test_command = args.test_cmd
    return orchestrator


def _print_fix_text(fix_results: list[FixResult]) -> None:
    """文本格式输出修复结果 (V2.21 P5-65 拆分: 抽 _compute_fix_totals + _print_fix_details)."""
    total_applied, total_skipped, total_errors = _compute_fix_totals(fix_results)

    print("\n🔧 Auto-fix 完成")
    print(f"  应用: {total_applied}")
    print(f"  跳过: {total_skipped}")
    print(f"  错误: {total_errors}")

    for result in fix_results:
        _print_fix_details(result)


def _compute_fix_totals(fix_results: list[FixResult]) -> tuple[int, int, int]:
    """计算修复总数 (applied/skipped/errors 三元组, 模块级 helper).

    Args:
        fix_results: FixResult 列表

    Returns:
        (total_applied, total_skipped, total_errors) 三元组
    """
    total_applied = sum(len(r.applied) for r in fix_results)
    total_skipped = sum(len(r.skipped) for r in fix_results)
    total_errors = sum(len(r.errors) for r in fix_results)
    return total_applied, total_skipped, total_errors


def _print_fix_details(result: FixResult) -> None:
    """打印单文件修复详情 (模块级 helper).

    Args:
        result: 单个 FixResult
    """
    if result.applied:
        print(f"\n  📄 {result.file}:")
        for action in result.applied:
            print(f"    ✅ {action.rule_id} @ line {action.line}")
        if result.diff:
            print(f"    Diff:\n{result.diff[:200]}...")

    if result.skipped:
        for action in result.skipped:
            print(f"    ⏭️  {action.rule_id} @ line {action.line} (skipped)")

    if result.errors:
        for err in result.errors:
            print(f"    ❌ {err}")


def _fix_result_dicts(fix_results: list[FixResult]) -> list[dict[str, object]]:
    """将修复结果序列化为 JSON 兼容字典。"""
    return [
        {
            "file": r.file,
            "applied": [{"rule_id": a.rule_id, "line": a.line} for a in r.applied],
            "skipped": [{"rule_id": a.rule_id, "line": a.line} for a in r.skipped],
            "errors": r.errors,
            "diff": r.diff,
        }
        for r in fix_results
    ]


def _handle_auto_fix(args: argparse.Namespace) -> int:
    """Handle auto-fix command."""
    from pathlib import Path

    from tools.scripts.app_config import get_setting

    jobs = getattr(args, "jobs", None) or int(str(get_setting("jobs", 4)))

    results = _resolve_attr("_collect_check_results")(args.path, jobs)

    orchestrator = _resolve_attr("_build_fix_orchestrator")(args)
    fix_results = orchestrator.execute_plan(
        orchestrator.create_plan(results),
        Path.cwd(),
    )

    total_errors = sum(len(r.errors) for r in fix_results)

    if args.format == "text":
        _print_fix_text(fix_results)
    elif args.format == "json":
        print(json.dumps(_fix_result_dicts(fix_results), indent=2, ensure_ascii=False))

    return 0 if total_errors == 0 else 1
