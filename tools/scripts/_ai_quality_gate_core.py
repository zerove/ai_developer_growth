"""AI 代码质量门禁核心：单文件检查分派、常量真源与 main 入口（ADR-105）。

常量真源（MAX_FILE_LINES 等 5 个）集中于本模块；MAX_FILE_LINES 按 ADR-091
转发 rules_engine.complexity_checker._extract_thresholds 的 max_lines_per_file。
本模块先定义常量、再导入子模块实现，以支持子模块引用常量时的循环导入。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from tools.scripts.rules_engine.complexity_checker import _extract_thresholds

MAX_FILE_LINES = _extract_thresholds({})["max_lines_per_file"]

_ALL_CHECKS = [
    "annotation",
    "security",
    "type",
    "error",
    "structure",
    "language_rules",
]

_DEFAULT_CHECKS = ["annotation", "security", "type", "error"]

_FILE_EXTENSIONS = [
    "*.py",
    "*.ts",
    "*.tsx",
    "*.js",
    "*.jsx",
    "*.rs",
    "*.go",
    "*.java",
    "*.kt",
    "*.cs",
    "*.php",
    "*.rb",
    "*.cpp",
    "*.swift",
    "*.scala",
    "*.ex",
    "*.exs",
    "*.lua",
    "*.zig",
    "*.r",
    "*.R",
    "*.clj",
    "*.hs",
    "*.dart",
    "*.ps1",
]

_SUPPORTED_SUFFIXES = {ext[1:] for ext in _FILE_EXTENSIONS}

from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    check_annotation,
    check_error_patterns,
    check_security_patterns,
    check_structure_patterns,
    check_type_patterns,
)
from tools.scripts._ai_quality_gate_collect import _collect_files, _determine_checks, _parse_args  # noqa: E402
from tools.scripts._ai_quality_gate_output import _print_results, _run_checks  # noqa: E402

__all__ = [
    "MAX_FILE_LINES",
    "_ALL_CHECKS",
    "_DEFAULT_CHECKS",
    "_FILE_EXTENSIONS",
    "_SUPPORTED_SUFFIXES",
    "_build_file_not_found",
    "_extract_thresholds",
    "_run_check_dispatch",
    "check_file",
    "main",
]


def check_file(filepath: Path, checks: list[str]) -> dict[str, Any]:
    """向后兼容: 检查单个文件.

    V2.20 P4-53 拆分: 抽 _run_check_dispatch 收口 5 类 check → extend 委托,
    _build_file_not_found 收口文件不存在失败响应,
    主函数仅 result 初始化 + 委托 + 注解检查.
    """
    result: dict[str, Any] = {
        "file": str(filepath),
        "issues": [],
        "passed": True,
        "has_annotation": False,
    }

    if not filepath.exists():
        return _build_file_not_found(filepath, result)

    all_issues = _run_check_dispatch(filepath, checks)

    # Check for AI annotation
    content = filepath.read_text(encoding="utf-8")
    import re

    if re.search(r"# \[AI-GEN\]", content):
        result["has_annotation"] = True

    result["issues"] = all_issues
    result["passed"] = len(all_issues) == 0
    return result


def _run_check_dispatch(filepath: Path, checks: list[str]) -> list[dict[str, Any]]:
    """按 checks 列表分派 5 类 check 函数 (模块级 helper).

    Args:
        filepath: 文件路径
        checks: 启用的 check 名称列表

    Returns:
        累积的所有 issues
    """
    all_issues: list[dict[str, Any]] = []
    if "annotation" in checks:
        all_issues.extend(check_annotation(filepath))
    if "security" in checks:
        all_issues.extend(check_security_patterns(filepath))
    if "type" in checks:
        all_issues.extend(check_type_patterns(filepath))
    if "error" in checks:
        all_issues.extend(check_error_patterns(filepath))
    if "structure" in checks:
        all_issues.extend(check_structure_patterns(filepath))
    return all_issues


def _build_file_not_found(filepath: Path, result: dict[str, Any]) -> dict[str, Any]:
    """构造文件不存在时的失败响应 (模块级 helper).

    Args:
        filepath: 不存在的文件路径
        result: 主函数初始化的 result dict

    Returns:
        包含错误 issue + passed=False 的 result
    """
    result["issues"].append(
        {
            "line": 0,
            "type": "error",
            "message": f"文件不存在: {filepath}",
            "code": "",
        }
    )
    result["passed"] = False
    return result


def main() -> None:
    """主函数"""
    args = _parse_args()
    checks = _determine_checks(args)

    print("=" * 60)
    print("  AI 代码质量门禁 (rules_engine v1.0.0)")
    print("=" * 60)
    print(f"  检查项: {', '.join(checks)}")
    print("=" * 60)

    filtered_files = _collect_files(args)
    if not filtered_files:
        print("  未找到可检查的文件")
        sys.exit(0)

    results = _run_checks(args, filtered_files)
    exit_code = _print_results(results, args.format)
    sys.exit(exit_code)
