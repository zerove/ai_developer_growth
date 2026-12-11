from __future__ import annotations

from typing import Any

from tools.scripts.adg_cli.core import _get_rules_path
from tools.scripts.adg_cli.detect import _load_yaml


def load_rules_for_language(language: str) -> dict[str, Any]:
    """Load anti-pattern rules for a specific language (ADR-092: 委托引擎单源).

    返回值契约保持: 含 language 键, anti_patterns 为语言规则在前、
    common 安全规则次之且语言 supersedes 已过滤（引擎 _merge_common_rules
    同语义）。因 cmd_check._load_and_merge_rules 会就地追加自定义规则并
    改写 severity，返回值做条目级拷贝，避免污染引擎缓存对象。
    """
    from tools.scripts.rules_engine.rule_loader import load_rules as _engine_load_rules

    rules = _engine_load_rules(language, _get_rules_path())
    copied_patterns = [
        dict(pattern) if isinstance(pattern, dict) else pattern for pattern in rules.get("anti_patterns", [])
    ]
    return {"anti_patterns": copied_patterns, "language": language}


def load_framework_rules(framework: str) -> dict[str, Any]:
    """Load anti-pattern rules for a specific framework."""
    rules_path = _get_rules_path()
    fw_rules_file = rules_path / "frameworks" / framework / "rules.d" / "anti_patterns.yml"

    if fw_rules_file.exists():
        return _load_yaml(fw_rules_file)
    return {"anti_patterns": []}
