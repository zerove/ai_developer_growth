"""_report_generator_junit helpers (ADR-088 split)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.scripts.report_generator import ReportItem


def _xml_escape(s: str) -> str:
    """Escape XML special characters."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _build_header_lines(
    total_errors: int,
    total_warnings: int,
    total_tests: int,
    failures: int,
) -> list[str]:
    """构建 JUnit XML 头部 (XML decl + testsuite 开标签).

    V2.18 P3-3 拆分: 从 generate_junit_xml (C=14) 抽出.
    """
    return [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<testsuite name="language-rules" tests="{total_tests}" '
        f'failures="{failures}" errors="{total_errors}" warnings="{total_warnings}">',
    ]


def _build_failure_testcase(result: ReportItem) -> list[str]:
    """构建失败 case 的 XML 块 (含 failure 子标签).

    V2.18 P3-3 拆分: 从 generate_junit_xml (C=14) 抽出.
    包含首个 error severity issue, 后续 issue 截断.
    """
    testcase = f'  <testcase name="{_xml_escape(result.file)}" classname="{result.language}">'
    lines = [testcase]
    for issue in result.issues:
        if issue.severity == "error":
            lines.append(f'    <failure message="{_xml_escape(issue.message)}">')
            lines.append(f"      {issue.rule_id}: {issue.message} (line {issue.line})")
            lines.append("    </failure>")
            lines.append("  </testcase>")
            return lines
    return [*lines, f"{testcase}</testcase>"]
