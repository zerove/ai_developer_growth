"""_report_generator_html helpers (ADR-088 split)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.scripts.report_generator import ReportItem


def _html_escape(s: str) -> str:
    """Escape HTML special characters."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _count_severity_totals(results: Sequence[ReportItem]) -> dict[str, int]:
    """统计 results 中 errors / warnings / info 总数.

    V2.19 P3-33 拆分: 从 _count_html_summary (B=6) 抽出.
    """
    return {
        "total_errors": sum(r.error_count for r in results),
        "total_warnings": sum(r.warning_count for r in results),
        "total_info": sum(r.info_count for r in results),
    }


def _build_result_row(result: ReportItem) -> list[str]:
    """构建单条 result 的 HTML 表格行 (含最多 3 条 detail).

    V2.18 P3-11 拆分: 从 generate_html_report (C=11) 抽出.
    """
    status_class = "pass" if result.passed else "fail"
    rows: list[str] = [
        f"""      <tr class="{status_class}">
        <td>{_html_escape(result.file)}</td>
        <td>{result.language}</td>
        <td class="num">{result.error_count}</td>
        <td class="num">{result.warning_count}</td>
        <td class="num">{result.info_count}</td>
        <td>{"PASS" if result.passed else "FAIL"}</td>
      </tr>"""
    ]
    if not result.passed:
        for issue in result.issues[:3]:
            rows.append(f"""      <tr class="detail">
        <td colspan="6">[{issue.severity}] {issue.rule_id}: {_html_escape(issue.message)} (line {issue.line})</td>
      </tr>""")
    return rows


def _build_html_template(counts: dict[str, int], table_rows: list[str]) -> str:
    """组装完整 HTML 文档 (含 CSS + summary + table).

    V2.18 P3-11 拆分: 从 generate_html_report (C=11) 抽出.
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Language Rules Report</title>
  <style>
    body {{ font-family: -apple-system, sans-serif; margin: 2rem; }}
    .summary {{ display: flex; gap: 2rem; margin-bottom: 2rem; }}
    .card {{ padding: 1rem 1.5rem; border-radius: 8px; }}
    .card.error {{ background: #fee; border: 1px solid #fcc; }}
    .card.warn {{ background: #ffd; border: 1px solid #ff8; }}
    .card.pass {{ background: #efe; border: 1px solid #8c8; }}
    .card.info {{ background: #eef; border: 1px solid #88c; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ padding: 0.5rem 1rem; border: 1px solid #ddd; text-align: left; }}
    th {{ background: #f5f5f5; }}
    tr.pass td {{ background: #efe; }}
    tr.fail td {{ background: #fee; }}
    tr.detail td {{ background: #f9f9f9; font-size: 0.9em; color: #666; }}
    .num {{ text-align: right; }}
  </style>
</head>
<body>
  <h1>Language Rules Report</h1>
  <div class="summary">
    <div class="card pass"><strong>{counts["passed_count"]}</strong> files passed</div>
    <div class="card error"><strong>{counts["total_errors"]}</strong> errors</div>
    <div class="card warn"><strong>{counts["total_warnings"]}</strong> warnings</div>
    <div class="card info"><strong>{counts["total_info"]}</strong> info</div>
  </div>
  <table>
    <tr><th>File</th><th>Language</th><th>Errors</th><th>Warnings</th><th>Info</th><th>Status</th></tr>
{chr(10).join(table_rows)}
  </table>
</body>
</html>"""
