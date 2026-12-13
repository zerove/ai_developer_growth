"""audit_to_pr 审计核心域真源（ADR-138）：运行审计、解析输出与报告格式化。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from tools.scripts._audit_to_pr_cli import _build_audit_cmd as _build_audit_cmd
from tools.scripts._audit_to_pr_counts import _count_violations_by_severity as _count_violations_by_severity
from tools.scripts._audit_to_pr_format import _build_failed_checks_section as _build_failed_checks_section
from tools.scripts._audit_to_pr_format import _build_footer as _build_footer
from tools.scripts._audit_to_pr_format import _build_passed_checks_section as _build_passed_checks_section
from tools.scripts._audit_to_pr_format import _build_raw_output_section as _build_raw_output_section
from tools.scripts._audit_to_pr_format import _build_report_footer as _build_report_footer
from tools.scripts._audit_to_pr_format import _build_report_header as _build_report_header
from tools.scripts._audit_to_pr_format import _build_summary_lines as _build_summary_lines
from tools.scripts._audit_to_pr_format import _build_violations_table as _build_violations_table
from tools.scripts._audit_to_pr_format import _format_audit_error as _format_audit_error
from tools.scripts._audit_to_pr_format import _format_audit_result as _format_audit_result
from tools.scripts._audit_to_pr_parse import _parse_check_line as _parse_check_line
from tools.scripts._audit_to_pr_parse import _parse_failed_summary_line as _parse_failed_summary_line
from tools.scripts._audit_to_pr_resolver import _resolve_attr


def run_governance_audit(full: bool = True) -> dict[str, Any]:
    """运行治理审计并返回结构化结果 (orchestrator).

    V2.19 P3-37 拆分: 从 B=6 / 40 行函数拆出 3 个 helper.
    主函数仅负责: 构造命令 → 委托 subprocess + 2 个 formatter → 收集.
    """
    cmd = _resolve_attr("_build_audit_cmd")(full)
    try:
        result = _resolve_attr("subprocess").run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
            cwd=Path(__file__).resolve().parent.parent.parent,
        )
        return _resolve_attr("_format_audit_result")(result)
    except _resolve_attr("subprocess").TimeoutExpired:
        return _resolve_attr("_format_audit_error")("Audit timed out after 600 seconds")
    except Exception as e:  # noqa: BLE001 -- 审计子进程边界（TimeoutExpired 已单独处理）：mock/真实子进程的任意失败都转格式化错误
        return _resolve_attr("_format_audit_error")(str(e))


_AUDIT_SEPARATOR = "————————————————————————————————————————"


def _process_audit_line(
    line: str,
    checks: list[dict[str, Any]],
    failed_checks: list[str],
    passed_checks: list[str],
) -> None:
    """处理单行 audit 输出, 累加到 3 个 list.

    V2.19 P3-38 拆分: 从 parse_audit_output (B=6) 抽出.
    跳过分隔行; 处理 check 行 + failed summary 行.
    """
    if _AUDIT_SEPARATOR in line:
        return
    check = _parse_check_line(line.strip())
    if check is not None:
        name, passed = check
        if passed:
            passed_checks.append(name)
        else:
            failed_checks.append(name)
        checks.append({"name": name, "passed": passed})

    failed_summary = _parse_failed_summary_line(line)
    if failed_summary is not None:
        failed_checks.clear()
        failed_checks.extend(failed_summary)


def parse_audit_output(output: str) -> dict[str, Any]:
    """解析审计输出, 提取关键信息 (orchestrator).

    V2.19 P3-38 拆分: 从 B=6 / 35 行主函数拆出 _process_audit_line + 提升常量.
    主函数仅负责: 初始化 3 list → 委托 _process_audit_line → 汇总.
    """
    checks: list[dict[str, Any]] = []
    failed_checks: list[str] = []
    passed_checks: list[str] = []

    for line in output.split("\n"):
        _process_audit_line(line, checks, failed_checks, passed_checks)

    return {
        "total_checks": len(checks),
        "passed": len(passed_checks),
        "failed": len(failed_checks),
        "checks": checks,
        "failed_check_names": failed_checks,
        "passed_check_names": passed_checks,
    }


def format_pr_report(audit_result: dict[str, Any], parsed: dict[str, Any]) -> str:
    """格式化为 GitHub PR 报告。"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    success = audit_result["success"]

    report = []
    report.extend(_resolve_attr("_build_report_header")(timestamp, success))
    report.extend(_resolve_attr("_build_summary_lines")(parsed))
    report.extend(_resolve_attr("_build_failed_checks_section")(parsed))
    report.extend(_resolve_attr("_build_passed_checks_section")(parsed))
    report.extend(_resolve_attr("_build_raw_output_section")(audit_result, success))
    report.extend(_resolve_attr("_build_footer")())

    return "\n".join(report)


def format_audit_results_json(json_input: str) -> str:
    """兼容旧版本: 将 JSON 违规数据格式化为 PR 评论 (orchestrator).

    V2.18 P3-8 拆分: 从 C=12 / 50 行主函数拆出 4 个 helper.
    主函数仅负责: 解析 → 头部 → 表格 → 尾部.
    """
    try:
        violations = json.loads(json_input)
    except json.JSONDecodeError:
        return "❌ Error: Invalid JSON input provided to audit-to-pr."

    if not violations:
        return "✨ **治理审计**: 未发现规范违规。做得好！"

    counts = _resolve_attr("_count_violations_by_severity")(violations)
    report = [
        "## ⚖️ 治理审计报告 (JSON 输入模式)",
        f"自动审计发现 **{len(violations)}** 个规范违规。",
        f"- 🔴 **Critical**: {counts['Critical']}",
        f"- 🟡 **Warning**: {counts['Warning']}",
        f"- 🔵 **Info**: {counts['Info']}",
        "",
    ]
    report.extend(_resolve_attr("_build_violations_table")(violations))
    report.extend(_resolve_attr("_build_report_footer")())

    return "\n".join(report)


format_audit_results = format_audit_results_json
