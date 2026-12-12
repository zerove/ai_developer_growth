"""quality-gate 文件收集、检查选择与输出格式化（从 domain_checks 拆出，ADR-089）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.scripts.hooks.basic_checks import CODE_EXTENSIONS
from tools.scripts.rules_engine.logger import logger

_SKIP_DIR_PARTS = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    "site-packages",
    ".eggs",
    ".coverage",
    # 抗原产物/独立子项目（各有独立校验与发布流程）
    "mutants",
    "site",
    "examples",
    "ai-dev-framework",
}


def _collect_checkable_files(path: Path) -> list[Path]:
    """收集待检查的代码文件（供 run_quality_gate 与 baseline recompute 共用）。"""
    if path.is_file():
        return [path]
    files_to_check: list[Path] = []
    for ext in CODE_EXTENSIONS:
        files_to_check.extend(path.rglob(f"*{ext}"))
    return [f for f in files_to_check if not _SKIP_DIR_PARTS.intersection(f.parts)]


def _determine_checks(
    *,
    full: bool,
    check_annotation: bool,
    check_security: bool,
    check_type: bool,
    check_error: bool,
    check_structure: bool,
    check_patterns: bool,
) -> list[str]:
    """根据参数决定要运行的检查列表。

    ADR-016 拆分: 从 run_quality_gate (C=41) 抽出。
    """
    if full or check_patterns:
        return [
            "annotation",
            "security",
            "type",
            "error",
            "structure",
            "language_rules",
        ]
    checks: list[str] = []
    if check_annotation:
        checks.append("annotation")
    if check_security:
        checks.append("security")
    if check_type:
        checks.append("type")
    if check_error:
        checks.append("error")
    if check_structure:
        checks.append("structure")
    if not checks:
        return ["annotation", "security", "type", "error"]
    return checks


def _record_run_history(
    all_results: list[tuple[Path, dict[str, Any]]],
    passed_count: int,
    failed_count: int,
    total_issues: int,
) -> None:
    """记录运行历史到 store, 失败不影响检查结果。

    ADR-016 拆分: 从 run_quality_gate 抽出。
    """
    try:
        from tools.scripts.rules_engine.store import get_connection, record_run

        record_run(
            get_connection(),
            {
                "summary": {
                    "total_files": len(all_results),
                    "errors": total_issues,
                    "warnings": 0,
                    "info": 0,
                    "passed": passed_count,
                    "failed": failed_count,
                },
                "results": [{"file": str(f), **r} for f, r in all_results],
            },
        )
    except Exception as e:  # noqa: BLE001 -- 历史存储为旁路边界（既有注释），失败记警告不影响检查结果
        logger.warning(f"记录质量检查历史失败: {e}")


def _format_output(
    all_results: list[tuple[Path, dict[str, Any]]],
    format: str,
    baseline_exempt: int,
    baseline_note: str,
    meta: dict[str, Any] | None = None,
) -> str:
    """格式化输出 (V2.21 P5-68 拆分: 抽 _format_text_output + _format_json_output)."""
    passed_count, failed_count, total_issues = _compute_output_totals(all_results)
    if format == "json":
        return _format_json_output(all_results, passed_count, failed_count, total_issues, baseline_exempt, meta=meta)
    return _format_text_output(all_results, passed_count, failed_count, total_issues, baseline_note)


def _compute_output_totals(
    all_results: list[tuple[Path, dict[str, Any]]],
) -> tuple[int, int, int]:
    """计算 passed/failed/total_issues 三元组 (模块级 helper).

    Args:
        all_results: (Path, result_dict) 列表

    Returns:
        (passed_count, failed_count, total_issues) 三元组
    """
    passed_count = sum(1 for _, r in all_results if r["passed"])
    failed_count = len(all_results) - passed_count
    total_issues = sum(len(r["issues"]) for _, r in all_results)
    return passed_count, failed_count, total_issues


def _format_text_output(
    all_results: list[tuple[Path, dict[str, Any]]],
    passed_count: int,
    failed_count: int,
    total_issues: int,
    baseline_note: str,
) -> str:
    """格式化为 text (✅/❌ emoji + issue 列表 + 汇总, 模块级 helper).

    Args:
        all_results: (Path, result_dict) 列表
        passed_count: 通过数
        failed_count: 失败数
        total_issues: 问题总数
        baseline_note: 基线说明 (可空)

    Returns:
        text 格式字符串
    """
    lines: list[str] = []
    for filepath, result in all_results:
        if result["passed"]:
            lines.append(f"✅ {filepath}")
        else:
            lines.append(f"❌ {filepath} ({len(result['issues'])} issues)")
            for issue in result["issues"][:5]:
                lines.append(f"   Line {issue['line']}: [{issue['type']}] {issue['message']}")
            if len(result["issues"]) > 5:
                lines.append(f"   ... and {len(result['issues']) - 5} more")
    lines.append(f"\nSummary: {passed_count} passed, {failed_count} failed, {total_issues} issues")
    if baseline_note:
        lines.append(f"Baseline: {baseline_note}")
    return "\n".join(lines)


def _format_json_output(
    all_results: list[tuple[Path, dict[str, Any]]],
    passed_count: int,
    failed_count: int,
    total_issues: int,
    baseline_exempt: int,
    meta: dict[str, Any] | None = None,
) -> str:
    """格式化为 JSON (summary + results + 可选 meta, 模块级 helper).

    Args:
        meta: 可选诊断元数据（如 cache/degraded/failed_files），向后兼容追加。
    """
    payload: dict[str, Any] = {
        "summary": {
            "passed": passed_count,
            "failed": failed_count,
            "total_files": len(all_results),
            "total_issues": total_issues,
            "baseline_exempt": baseline_exempt,
        },
        "results": [{"file": str(f), **r} for f, r in all_results],
    }
    if meta:
        payload["meta"] = meta
    return json.dumps(payload, indent=2, ensure_ascii=False)
