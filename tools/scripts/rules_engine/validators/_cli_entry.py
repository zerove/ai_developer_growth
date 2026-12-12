"""CLI 入口编排域（自 cli.py 拆分，函数体逐字搬移；main 调用经子模块 import 绑定）。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ._cli_fix import _apply_auto_fix, _check_thresholds
from ._cli_output import _print_json_results, _print_text_results
from ._cli_parser import build_parser
from ._cli_validate import _collect_results
from .health import calculate_health_score
from .models import ValidationResult


def print_results(results: list[ValidationResult], use_json: bool = False) -> int:
    """Print validation results. Returns exit code (0=pass)."""
    if use_json:
        return _print_json_results(results)
    return _print_text_results(results)


def _load_custom_rules(args: argparse.Namespace, path: Path) -> Any:
    """Load custom rules based on args."""
    from .pipeline import load_custom_rules

    if args.custom_rules:
        return load_custom_rules(args.custom_rules)
    elif args.auto_detect or path.is_dir():
        project_dir = path if path.is_dir() else path.parent
        return load_custom_rules(project_dir)
    return None


def _handle_auto_fix(results: list[ValidationResult], dry_run: bool) -> int | None:
    """Apply auto-fixes; returns an exit code only when the stage owns the exit.

    ``dry_run=True`` 仅表示"不写盘", 不得跳过后续输出阶段（ADR-073 配套修复）。

    历史形态是 ``_apply_auto_fix`` 返回 ``-1`` 表示"提前退出", 本层把它翻成
    ``0`` 并让 ``main`` 立即 return。ADR-072 的 gating 让**不传 ``--fix`` 也
    必须走 dry_run**, 于是该信号被大面积误触发 —— ``results`` 为空时
    ``--json`` / ``--health-score`` 输出被整段吞掉。现已移除该信号:
    auto-fix 阶段只负责"修或不修", 不再越权决定"要不要继续往下走"。
    """
    _apply_auto_fix(results, dry_run=dry_run)
    return None


def _handle_health_score(results: list[ValidationResult]) -> None:
    """Handle health score display."""
    health = calculate_health_score(results)
    print(f"\n  Health Score: {health.score}/100 (Grade: {health.grade})")
    for detail in health.details:
        print(f"    - {detail}")


def _handle_linters(args: argparse.Namespace, path: Path) -> None:
    """Handle linter aggregation."""
    if not args.linters:
        return

    from tools.scripts.linter_runner import run_linter_aggregation

    linter_issues = run_linter_aggregation(path, args.linters)
    if linter_issues:
        print(f"\n  Linter Results ({len(linter_issues)} issues from {', '.join(args.linters)}):")
        for issue in linter_issues[:20]:
            print(f"    [{issue['linter']}] {issue['file']}:{issue['line']} {issue['message']}")
        if len(linter_issues) > 20:
            print(f"    ... and {len(linter_issues) - 20} more")


def _handle_output(results: list[ValidationResult], args: argparse.Namespace) -> int | None:
    """Handle output formats. Returns exit code if handled, None otherwise (V2.21 P5-59 拆分: 抽 _emit_non_text_output)."""
    if args.format != "text" or args.json_output:
        return _emit_non_text_output(results, args)
    return None


def _emit_non_text_output(results: list[ValidationResult], args: argparse.Namespace) -> int:
    """处理非 text 输出 (json/yaml/etc) + 检查 thresholds (V2.21 P5-59 拆分: 复用已有 _check_thresholds)."""
    from tools.scripts.report_generator import write_report

    fmt = "json" if args.json_output else args.format
    content = write_report(results, fmt, args.output)
    if content and not args.output:
        print(content)

    threshold_fail = _check_thresholds(results, args.max_errors, args.max_warnings, args.fail_on_warnings)
    return threshold_fail if threshold_fail is not None else 0


def _handle_text_output(results: list[ValidationResult], args: argparse.Namespace) -> int:
    """Handle text output format."""
    exit_code = print_results(results, use_json=False)
    threshold_fail = _check_thresholds(results, args.max_errors, args.max_warnings, args.fail_on_warnings)
    if threshold_fail is not None:
        return threshold_fail
    return exit_code


def main() -> int:
    """Main entry point for validate_language_rules CLI."""
    parser = build_parser()
    args = parser.parse_args()

    if not args.path.exists():
        print(f"Error: Path not found: {args.path}", file=sys.stderr)
        return 1

    language = args.lang

    # Load custom rules
    custom_rules = _load_custom_rules(args, args.path)

    results = _collect_results(args, language, custom_rules)
    if results is None:
        return 1

    # Auto-fix
    #
    # ADR-072 配套修复：``--fix`` 此前被解析、被 ``--help`` 文档化，却从未
    # 被读取（``args.fix`` 引用数为 0），而 ``_handle_auto_fix`` 是**无条件**
    # 调用的。也就是说"不写盘"并不来自任何设计，而只是恰好没有可应用的
    # ``fix_replacement`` —— 一旦有人给规则加上该字段，CLI 就会在用户
    # **没有传 --fix** 的情况下静默改写代码。
    #
    # 现改为显式 gating：只有传了 ``--fix`` 才尝试写盘；``--dry-run`` 优先。
    fix_exit = _handle_auto_fix(results, args.dry_run or not args.fix)
    if fix_exit is not None:
        return fix_exit

    # Health score
    if args.health_score:
        _handle_health_score(results)

    # Linter aggregation
    _handle_linters(args, args.path)

    # Output handling
    output_exit = _handle_output(results, args)
    if output_exit is not None:
        return output_exit

    return _handle_text_output(results, args)
