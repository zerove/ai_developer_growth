"""Rule loading, merging, and common rules injection.

Provides cached, lazy rule loading with common rules auto-injection.
"""

from __future__ import annotations

import functools
import sys
from pathlib import Path
from typing import Any

import yaml

# ──────────────────────────────────────────────────────────
# Cached rule loading (#7 lazy loading)
# ──────────────────────────────────────────────────────────


@functools.lru_cache(maxsize=64)
def _load_raw_rules(rule_path_str: str) -> dict[str, Any]:
    """Load raw YAML rules with LRU cache (keyed by path string for hashability)."""
    rule_path = Path(rule_path_str)
    if not rule_path.exists():
        return {}
    with open(rule_path) as f:
        data = yaml.safe_load(f)
    return data if isinstance(data, dict) else {}


def load_rules(language: str, framework_dir: Path | None = None) -> dict[str, Any]:
    """Load rules for a language, merging with common rules.

    委托给 rules_engine.rule_loader: 本模块曾是它的无缓存分叉, 已产生行为分歧 ——
    原实现在语言缺少 languages/<lang>/rules.d/anti_patterns.yml 时提前返回
    embedded 规则并跳过 common 规则合并, 导致 C 语言拿到 0 条通用规则
    (引擎侧为 28 条)。引擎的 fallback 路径同样会合并 common 规则。
    """
    from tools.scripts.rules_engine.rule_loader import load_rules as _engine_load_rules

    return _engine_load_rules(language, framework_dir)


def load_custom_rules(project_dir: Path) -> dict[str, Any]:
    """Load custom rules from .ai-rules/ directory."""
    custom_dir = project_dir / ".ai-rules"
    if not custom_dir.exists():
        return {}

    merged: dict[str, Any] = {}
    for yml_file in sorted(custom_dir.glob("*.yml")):
        try:
            data = _load_raw_rules(str(yml_file))
            if data:
                data = _normalize_rules_keys(data)
                merged = _merge_rules(merged, data)
        except Exception as e:
            print(f"Warning: Failed to load {yml_file}: {e}", file=sys.stderr)

    if merged:
        try:
            from tools.scripts.rules_engine.rule_loader import _drop_dangerous_patterns

            _drop_dangerous_patterns(merged)
        except Exception as e:
            print(f"Warning: Failed to drop dangerous custom rule patterns: {e}", file=sys.stderr)
    return merged


def _normalize_rules_keys(data: dict[str, Any]) -> dict[str, Any]:
    """归一化规则 key: custom_rules (canonical) 并入 anti_patterns (legacy 别名).

    _merge_rules 只认 anti_patterns key; 与 rule_loader.load_custom_rules /
    adg_cli load_project_config 的双 key 接受语义保持一致。
    """
    canonical = data.get("custom_rules")
    if not canonical:
        return data
    return {**data, "anti_patterns": list(data.get("anti_patterns") or []) + list(canonical)}


def _merge_rules(base: dict[str, Any], custom: dict[str, Any]) -> dict[str, Any]:
    """Merge custom rules into base rules (ADR-092: 委托引擎唯一实现).

    引擎实现为超集: anti_patterns/naming_conventions/complexity 走按 ID
    合并（整条替换 + severity_override），naming/thresholds 走 dict 更新。
    本模块原 update() 原地合并语义已废弃，见 ADR-092 决策 2。
    """
    from tools.scripts.rules_engine.rule_loader import _merge_rules as _engine_merge

    return _engine_merge(base, custom)


def _load_common_rules(framework_dir: Path) -> dict[str, Any]:
    """Load common cross-language rules."""
    common_path = framework_dir / "common" / "security.yml"
    if common_path.exists():
        return _load_raw_rules(str(common_path))
    return {}


def _get_embedded_rules(language: str) -> dict[str, Any]:
    """Fallback embedded rules for when YAML files are missing."""
    return {
        "language": language,
        "anti_patterns": [],
        "naming_conventions": [],
        "complexity": [],
    }
