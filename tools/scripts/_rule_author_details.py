"""规则详情收集（ADR-140: 自 rule_author 逐字拆出 _get_rule_details）。"""

from __future__ import annotations

import argparse

from tools.scripts._rule_author_helpers import _prompt_or_value, _prompt_required
from tools.scripts._rule_author_scaffold import _prompt_required_pair
from tools.scripts._rule_author_templates import SEVERITY_LEVELS


def _get_rule_details(args: argparse.Namespace, lang: str) -> dict[str, str] | None:
    """Get rule details from args or interactive input.

    V2.21 P5-4 拆分: 抽 _prompt_or_value 收口 args.X or input(prompt) 模式,
    _prompt_required 收口必填字段 + None 返回 (rule_id/name/message),
    主函数仅 3 段委托.
    """
    rule_id = _prompt_required(args.id, f"Rule ID (e.g., {lang}-my-rule): ", "Rule ID is required")
    if rule_id is None:
        return None

    name, message = _prompt_required_pair(args.name, args.message, "Name and message are required")
    if name is None or message is None:
        return None

    severity = _prompt_or_value(args.severity, f"Severity ({'/'.join(SEVERITY_LEVELS)}): ") or "warning"
    pattern = _prompt_or_value(args.pattern, "Regex pattern (leave empty for non-pattern rules): ")
    fix_hint = _prompt_or_value(args.fix_hint, "Fix hint (optional): ")

    return {
        "id": rule_id,
        "name": name,
        "severity": severity,
        "message": message,
        "pattern": pattern,
        "fix_hint": fix_hint,
    }
