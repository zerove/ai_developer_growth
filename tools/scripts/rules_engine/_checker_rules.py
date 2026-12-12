"""rules_engine.checker 的规则加载辅助。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts._common import rules_dir

from ._checker_markers import _detect_framework
from .logger import logger
from .rule_loader import load_rules_for_language


def _load_directory_rules(dirpath: Path, base_rules: dict[str, Any] | None) -> dict[str, Any] | None:
    """合并框架规则 + 域规则到 base_rules。

    ADR-014: 从 check_directory 拆出。框架/域规则均 optional，失败回退
    到 base_rules 不抛错。
    """
    rules = base_rules
    framework = _detect_framework(dirpath)
    if framework:
        try:
            fw_rules = load_rules_for_language(framework, rules_dir() / "frameworks" / framework)
            if rules:
                from .rule_loader import _merge_rules

                rules = _merge_rules(rules, fw_rules)
        except Exception as exc:  # noqa: BLE001 -- 框架规则加载为动态边界，失败记 debug 继续
            logger.debug(f"框架规则加载失败 {framework}: {exc}")

    try:
        from .rule_loader import load_domain_rules

        domain_rules = load_domain_rules(dirpath)
        if domain_rules.get("anti_patterns"):
            if rules:
                from .rule_loader import _merge_rules

                rules = _merge_rules(rules, domain_rules)
            else:
                rules = domain_rules
    except Exception as exc:  # noqa: BLE001 -- 域规则加载为动态边界，失败记 debug 继续
        logger.debug(f"域规则加载失败: {exc}")

    return rules
