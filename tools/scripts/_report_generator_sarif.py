"""_report_generator_sarif helpers (ADR-088 split)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tools.scripts.report_generator import ReportItem


def _build_sarif_rules(results: Sequence[ReportItem]) -> dict[str, dict[str, Any]]:
    """Build SARIF rule definitions from results."""
    rules: dict[str, dict[str, Any]] = {}
    for result in results:
        for issue in result.issues:
            if issue.rule_id not in rules:
                rules[issue.rule_id] = {
                    "id": issue.rule_id,
                    "shortDescription": {"text": issue.message},
                    "helpUri": f"https://github.com/example/rules/{issue.rule_id}",
                    "properties": {"category": issue.category},
                }
    return rules


def _map_severity_to_sarif_level(severity: str) -> str:
    """将 severity 映射到 SARIF level (error/warning/note).

    V2.19 P3-31 拆分: 从 _build_sarif_results (B=6) 抽出.
    """
    if severity == "error":
        return "error"
    if severity == "warning":
        return "warning"
    return "note"


def _build_sarif_result_entry(
    file_uri: str,
    rule_id: str,
    level: str,
    message: str,
    line: int,
    column: int,
) -> dict[str, Any]:
    """构造单条 SARIF result entry.

    V2.19 P3-31 拆分: 从 _build_sarif_results (B=6) 抽出.
    """
    return {
        "ruleId": rule_id,
        "level": level,
        "message": {"text": message},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": file_uri},
                    "region": {
                        "startLine": line,
                        "startColumn": column or 1,
                    },
                }
            }
        ],
    }
