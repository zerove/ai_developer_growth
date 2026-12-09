"""audit_to_pr 结果格式化辅助。"""

from __future__ import annotations

import subprocess
from typing import Any

from tools.scripts._audit_to_pr_counts import _severity_icon


def _format_audit_result(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    """格式化 audit subprocess 成功结果.

    V2.19 P3-37 拆分: 从 run_governance_audit (B=6) 抽出.
    """
    return {
        "success": result.returncode == 0,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode,
    }


def _format_audit_error(stderr: str, returncode: int = -1) -> dict[str, Any]:
    """格式化 audit subprocess 失败结果.

    V2.19 P3-37 拆分: 从 run_governance_audit (B=6) 抽出.
    """
    return {
        "success": False,
        "stdout": "",
        "stderr": stderr,
        "returncode": returncode,
    }


def _build_report_header(timestamp: str, success: bool) -> list[str]:
    """构建报告头部。"""
    return [
        "## ⚖️ 治理审计报告",
        f"**运行时间**: {timestamp}",
        f"**整体状态**: {'✅ 通过' if success else '❌ 失败'}",
        "",
        "### 📊 汇总",
    ]


def _build_summary_lines(parsed: dict[str, Any]) -> list[str]:
    """构建汇总行。"""
    return [
        f"- 总检查项: {parsed['total_checks']}",
        f"- ✅ 通过: {parsed['passed']}",
        f"- ❌ 失败: {parsed['failed']}",
        "",
    ]


def _build_failed_checks_section(parsed: dict[str, Any]) -> list[str]:
    """构建失败检查项章节。"""
    if parsed["failed"] == 0:
        return []
    lines = ["### ❌ 失败的检查项", ""]
    for check in parsed["checks"]:
        if not check["passed"]:
            lines.append(f"- **{check['name']}**")
    lines.append("")
    return lines


def _build_passed_checks_section(parsed: dict[str, Any]) -> list[str]:
    """构建通过检查项章节。"""
    if parsed["passed"] == 0:
        return []
    lines = ["### ✅ 通过的检查项", ""]
    for check in parsed["checks"]:
        if check["passed"]:
            lines.append(f"- {check['name']}")
    lines.append("")
    return lines


def _build_raw_output_section(audit_result: dict[str, Any], success: bool) -> list[str]:
    """构建原始输出章节。"""
    lines = []
    if audit_result.get("stdout"):
        lines.extend(
            [
                "<details>",
                "<summary>📄 完整审计输出 (点击展开)</summary>",
                "",
                "```",
                audit_result["stdout"],
                "```",
                "",
                "</details>",
                "",
            ]
        )
    if audit_result.get("stderr") and not success:
        lines.extend(
            [
                "<details>",
                "<summary>⚠️ 错误输出 (点击展开)</summary>",
                "",
                "```",
                audit_result["stderr"],
                "```",
                "",
                "</details>",
                "",
            ]
        )
    return lines


def _build_violations_table(violations: list[dict[str, Any]]) -> list[str]:
    """构建 markdown 表格行 (含表头).

    V2.18 P3-8 拆分: 从 format_audit_results_json (C=12) 抽出.
    """
    lines = [
        "### 📋 违规详情",
        "| Severity | Rule ID | Message |",
        "| :--- | :--- | :--- |",
    ]
    for v in violations:
        sev = v.get("severity", "Unknown")
        lines.append(f"| {_severity_icon(sev)} {sev} | `{v.get('rule_id', 'N/A')}` | {v.get('message', 'N/A')} |")
    return lines


def _build_report_footer() -> list[str]:
    """构建报告尾部 (分隔线 + 解决指南).

    V2.18 P3-8 拆分: 从 format_audit_results_json (C=12) 抽出.
    """
    return [
        "\n---\n",
        "**如何解决？**",
        "1. **修复代码**: 使变更符合项目规范。",
        "2. **覆盖规则**: 若为有意偏离，使用本地覆盖并提交至 `.ai-audit-history.json`。",
    ]


def _build_footer() -> list[str]:
    """构建报告尾部。"""
    return [
        "---",
        "*由 [AI-Native SDLC](https://github.com/zerove/ai_developer_growth) 自动生成*",
    ]
