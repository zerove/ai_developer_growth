"""Validator pipeline 的规则排除与合并辅助。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts._common import (
    merge_anti_patterns as _merge_anti_patterns,
)
from tools.scripts._common import (
    superseded_rule_ids as _superseded_rule_ids,
)


def _is_rule_excluded(pattern_def: dict[str, Any], filename: str, filepath: str) -> bool:
    """检查 rule 是否被 enabled=False 或 exclude_files 排除。"""
    if pattern_def.get("enabled") is False:
        return True
    exclude_files = pattern_def.get("exclude_files", [])
    if exclude_files and any(filename == ef or Path(filepath).match(ef) for ef in exclude_files):
        return True
    return False


def _merge_common_rules(base: dict[str, Any], common: dict[str, Any]) -> dict[str, Any]:
    """Merge common rules into base, dropping rules the base supersedes."""
    base_patterns = base.get("anti_patterns", [])
    superseded = _superseded_rule_ids(base_patterns)
    if not superseded:
        return _merge_rules(base, common)
    filtered = dict(common)
    filtered["anti_patterns"] = [
        pattern for pattern in common.get("anti_patterns", []) if pattern.get("id") not in superseded
    ]
    return _merge_rules(base, filtered)


def _merge_rules(base: dict[str, Any], custom: dict[str, Any]) -> dict[str, Any]:
    """Merge custom rules into base rules."""
    merged = dict(base)

    if custom.get("anti_patterns"):
        merged["anti_patterns"] = _merge_anti_patterns(merged.get("anti_patterns", []), custom["anti_patterns"])

    _merge_dict_section(merged, custom, "naming")
    _merge_dict_section(merged, custom, "thresholds")

    return merged


def _merge_dict_section(merged: dict[str, Any], custom: dict[str, Any], key: str) -> None:
    """合并 dict 段 (naming/thresholds)."""
    if custom.get(key):
        merged.setdefault(key, {}).update(custom[key])
