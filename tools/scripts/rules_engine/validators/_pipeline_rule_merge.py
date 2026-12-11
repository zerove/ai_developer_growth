"""Validator pipeline 的规则排除与合并辅助。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts._common import (
    superseded_rule_ids as _superseded_rule_ids,
)
from tools.scripts.rules_engine.rule_loader import _merge_rules as _merge_rules


def _is_rule_excluded(pattern_def: dict[str, Any], filename: str, filepath: str) -> bool:
    """检查 rule 是否被 enabled=False 或 exclude_files 排除。"""
    if pattern_def.get("enabled") is False:
        return True
    exclude_files = pattern_def.get("exclude_files", [])
    if exclude_files and any(filename == ef or Path(filepath).match(ef) for ef in exclude_files):
        return True
    return False


def _merge_common_rules(base: dict[str, Any], common: dict[str, Any]) -> dict[str, Any]:
    """Merge common rules into base, dropping rules the base supersedes.

    ADR-092: 委托引擎 rule_loader._merge_common_rules 单源实现；
    本模块仅保留 _is_rule_excluded 与公开名转发。
    """
    from tools.scripts.rules_engine.rule_loader import _merge_common_rules as _engine_merge_common

    return _engine_merge_common(base, common)


# ADR-092: _merge_rules 别名引擎实现导入于模块头（见上方 import），
# _superseded_rule_ids 保留转发供既有导入面。
__all__ = ["_is_rule_excluded", "_merge_common_rules", "_merge_rules", "_superseded_rule_ids"]
