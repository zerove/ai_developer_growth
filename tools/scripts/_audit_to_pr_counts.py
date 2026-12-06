"""audit_to_pr 严重性统计辅助。"""

from __future__ import annotations

from typing import Any


def _count_by_severity(violations: list[dict[str, Any]], severity: str) -> int:
    """统计 violations 中指定 severity 的数量。"""
    return sum(1 for v in violations if v.get("severity") == severity)


def _count_violations_by_severity(violations: list[dict[str, Any]]) -> dict[str, int]:
    """按严重性统计违规数。"""
    return {
        "Critical": _count_by_severity(violations, "Critical"),
        "Warning": _count_by_severity(violations, "Warning"),
        "Info": _count_by_severity(violations, "Info"),
    }


def _severity_icon(severity: str) -> str:
    """严重性字符串 → emoji 图标。"""
    return {"Critical": "🔴", "Warning": "🟡"}.get(severity, "🔵")
