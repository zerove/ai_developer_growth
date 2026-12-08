"""rule_author 辅助函数。"""

from __future__ import annotations

from typing import Any


def _build_rule(rule_details: dict[str, str]) -> dict[str, Any]:
    """Build rule dict from details."""
    new_rule: dict[str, Any] = {
        "id": rule_details["id"],
        "name": rule_details["name"],
        "severity": rule_details["severity"],
    }
    if rule_details["pattern"]:
        new_rule["pattern"] = rule_details["pattern"]
    if rule_details["message"]:
        new_rule["message"] = rule_details["message"]
    if rule_details["fix_hint"]:
        new_rule["fix_hint"] = rule_details["fix_hint"]
    return new_rule
