"""规则加载净化簇（拆分自 cmd_check 门面，ADR-135）。

``_load_and_merge_rules`` 经门面解析 ``load_rules_for_language`` /
``load_framework_rules``（``_facade``，ADR-103 范式），保 patch 面。
同簇互调经门面解析，保 monkeypatch 面。
"""

from __future__ import annotations

import re
import sys
from typing import Any

from tools.scripts.adg_cli.commands.cmd._cmd_check_flags import _is_truthy_flag


def _facade() -> Any:
    """解析 cmd_check 门面模块（ADR-103 解析器模式）。"""
    return sys.modules.get("tools.scripts.adg_cli.commands.cmd.cmd_check") or sys.modules[__name__]


# severity_overrides 的禁用值 (大小写不敏感): 命中即 enabled=False。
# 语义契约: 禁用必须走 enabled, 而非把 severity 设成未知值 ——
# 未知 severity 在 _severity_rank 中只映射为 rank-3, 规则仍会执行与展示。
_RULE_DISABLE_VALUES = {"off", "ignore", "disabled"}
_CUSTOM_RULE_ID_RECOMMENDED_RE = re.compile(r"[a-z0-9]+(?:[-_:.][a-z0-9]+)*")


def _strict_custom_rule_ids_enabled(project_config: dict[str, object] | None = None) -> bool:
    import os

    if _is_truthy_flag(os.getenv("ADG_STRICT_CUSTOM_RULE_IDS", "")):
        return True
    if isinstance(project_config, dict):
        return _is_truthy_flag(project_config.get("strict_custom_rule_ids"))
    return False


def _validate_custom_rule_id(raw_id: object, *, strict: bool = False) -> str | None:
    rule_id = raw_id.strip() if isinstance(raw_id, str) else ""
    if not rule_id or any(ch.isspace() for ch in rule_id):
        print(
            f"Warning: Skipping custom rule with invalid id ({raw_id!r}); id must be non-empty without whitespace",
            file=sys.stderr,
        )
        return None
    if strict and not _CUSTOM_RULE_ID_RECOMMENDED_RE.fullmatch(rule_id):
        print(
            "Warning: Skipping custom rule with non-conforming id "
            f"({raw_id!r}); strict mode requires lowercase ids like 'sec-001' or 'my-rule:id'",
            file=sys.stderr,
        )
        return None
    return rule_id


def _sanitize_custom_rule_patterns(rule: dict[str, object], rule_id: str) -> dict[str, object] | None:
    # ReDoS/危险 pattern 防护：与 rule_loader._drop_dangerous_patterns 同策略
    import re

    from tools.scripts.rules_engine.regex_cache import guard_pattern

    pattern = rule.get("pattern")
    exclude_pattern = rule.get("exclude_pattern")
    if isinstance(pattern, str):
        if guard_pattern(pattern, f"adg_cli/custom_rules#{rule_id}"):
            return None
        try:
            re.compile(pattern)
        except re.error:
            print(f"Warning: Skipping custom rule {rule_id!r} with invalid regex pattern", file=sys.stderr)
            return None
    normalized: dict[str, object] = rule
    if isinstance(exclude_pattern, str):
        drop_exclude = guard_pattern(exclude_pattern, f"adg_cli/custom_rules#{rule_id}#exclude")
        if not drop_exclude:
            try:
                re.compile(exclude_pattern)
            except re.error:
                drop_exclude = True
        if drop_exclude:
            normalized = {**rule}
            normalized.pop("exclude_pattern", None)
    return normalized


def _normalize_custom_rule(
    rule: object, language: str, *, strict_custom_rule_ids: bool = False
) -> dict[str, object] | None:
    """校验并净化单条 custom rule；无效或不适用时返回 None。"""
    if not isinstance(rule, dict):
        return None
    rule_id = _facade()._validate_custom_rule_id(rule.get("id"), strict=strict_custom_rule_ids)
    if rule_id is None:
        return None
    rule_lang = str(rule.get("language") or "").strip().lower()
    if rule_lang and rule_lang != language.strip().lower():
        return None
    return _facade()._sanitize_custom_rule_patterns(rule, rule_id)


def _apply_severity_overrides(rules: dict[str, object], project_config: dict[str, object]) -> None:
    """severity_overrides: 普通值改 severity; 禁用值置 enabled=False。"""
    severity_overrides = project_config.get("severity_overrides", {})
    if not isinstance(severity_overrides, dict):
        return
    anti_patterns = rules.get("anti_patterns", [])
    if not isinstance(anti_patterns, list):
        return
    for rule in anti_patterns:
        if not isinstance(rule, dict):
            continue
        override = severity_overrides.get(rule.get("id"))
        if override is None:
            continue
        # YAML 1.1 把裸 off/on/yes/no 解析成 bool: PyYAML 路径下
        # `severity_overrides: {x: off}` 到达此处是 False 而非字符串 "off",
        # 必须同时按 False 处理, 否则 else 分支会把 severity 设成 bool
        if override is False or (isinstance(override, str) and override.strip().lower() in _RULE_DISABLE_VALUES):
            rule["enabled"] = False
        else:
            rule["severity"] = override


def _load_and_merge_rules(language: str, framework: str | None, project_config: dict[str, object]) -> dict[str, object]:
    """Load rules and merge with framework and custom rules."""
    rules: dict[str, object] = _facade().load_rules_for_language(language)
    if framework:
        fw_rules = _facade().load_framework_rules(framework)
        anti_patterns = rules.get("anti_patterns")
        if isinstance(anti_patterns, list):
            anti_patterns.extend(fw_rules.get("anti_patterns", []))

    # 自定义规则 language 字段语义 (契约):
    #   无 language / 空 → 适用所有语言; 有值 → 必须与当前扫描语言一致
    custom_rules = project_config.get("custom_rules", [])
    if isinstance(custom_rules, list):
        anti_patterns = rules.get("anti_patterns")
        if isinstance(anti_patterns, list):
            strict_custom_rule_ids = _facade()._strict_custom_rule_ids_enabled(project_config)
            for rule in custom_rules:
                normalized = _facade()._normalize_custom_rule(
                    rule, language, strict_custom_rule_ids=strict_custom_rule_ids
                )
                if normalized is not None:
                    anti_patterns.append(normalized)

    _facade()._apply_severity_overrides(rules, project_config)
    return rules
