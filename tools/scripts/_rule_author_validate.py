"""Rule author 校验辅助。"""

from __future__ import annotations

import re
from typing import Any

SEVERITY_LEVELS = ["error", "warning", "info"]


def _validate_pattern(pattern: str) -> bool:
    """Validate regex pattern."""
    if pattern:
        try:
            re.compile(pattern)
        except re.error as e:
            print(f"Invalid regex pattern: {e}")
            return False
    return True


def _check_duplicate_id(data: dict[str, Any], rule_id: str) -> bool:
    """Check if rule ID already exists."""
    existing_ids = set()
    for cat in ["anti_patterns", "naming_conventions", "complexity"]:
        for existing_rule in data.get(cat, []):
            existing_ids.add(existing_rule.get("id", ""))

    if rule_id in existing_ids:
        print(f"Rule '{rule_id}' already exists. Use a different ID.")
        return True
    return False


def _check_required_fields(category: str, rule: dict[str, Any]) -> int:
    """检查 id + severity 必填字段。"""
    errors = 0
    if not rule.get("id"):
        print(f"  ✗ {category}: rule missing 'id'")
        errors += 1
    if not rule.get("severity"):
        print(f"  ✗ {category}/{rule.get('id', '?')}: missing 'severity'")
        errors += 1
    elif rule["severity"] not in SEVERITY_LEVELS:
        print(f"  ✗ {category}/{rule['id']}: invalid severity '{rule['severity']}'")
        errors += 1
    return errors


def _check_name(category: str, rule: dict[str, Any]) -> tuple[int, int]:
    """检查 name 必填字段。"""
    if not rule.get("name"):
        print(f"  ✗ {category}/{rule.get('id', '?')}: missing 'name'")
        return 0, 1
    return 0, 0


def _check_pattern(category: str, rule: dict[str, Any]) -> int:
    """检查 pattern 正则编译。"""
    if "pattern" not in rule:
        return 0
    try:
        re.compile(rule["pattern"])
    except re.error as e:
        print(f"  ✗ {category}/{rule['id']}: invalid regex: {e}")
        return 1
    return 0


def _check_test_cases(category: str, rule: dict[str, Any]) -> int:
    """遍历 test_cases 检查 code + should_match 必填。"""
    errors = 0
    for i, tc in enumerate(rule.get("test_cases", [])):
        if "code" not in tc:
            print(f"  ✗ {category}/{rule['id']}/test[{i}]: missing 'code'")
            errors += 1
        if "should_match" not in tc:
            print(f"  ✗ {category}/{rule['id']}/test[{i}]: missing 'should_match'")
            errors += 1
    return errors
