"""cmd_check 布尔开关辅助。"""

from __future__ import annotations


def _is_truthy_flag(value: object) -> bool:
    """将配置值解析为严格布尔开关。"""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value == 1
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "strict"}
    return False
