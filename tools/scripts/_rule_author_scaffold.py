"""规则脚手架命令（ADR-140: 自 rule_author 逐字拆出）。

规则目录经门面活属性 _rules_dir 解析：_resolve_rules_dir 经门面模块取当前绑定，
保 patch("tools.scripts.rule_author._rules_dir") 替身面；
_get_rule_details 经门面解析（保其替身面，若有人 patch 门面名）。
命令行解析入口在门面 rule_author.main，本模块零依赖门面加载期符号。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from tools.scripts._common import rules_dir as _rules_dir_impl
from tools.scripts._rule_author_helpers import (
    _build_rule,
    _load_rule_file,
    _prompt_or_value,
    _save_rule_file,
    _summarize_validation,
    _validate_single_rule,
)
from tools.scripts._rule_author_templates import TEMPLATES
from tools.scripts._rule_author_validate import _check_duplicate_id, _validate_pattern


def _resolve_rules_dir() -> Path:
    """经门面模块解析当前 _rules_dir 绑定（活属性，替身可换）。

    门面模块尚未加载完成时回退到 _rules_dir_impl（与门面初始绑定同一对象）。
    """
    facade = sys.modules.get("tools.scripts.rule_author")
    resolver = getattr(facade, "_rules_dir", None) if facade is not None else None
    return Path(resolver()) if resolver is not None else _rules_dir_impl()


def _get_rule_details(args: argparse.Namespace, lang: str) -> dict[str, str] | None:
    """经门面解析 _get_rule_details（逐字体在门面 _rule_author_details）。"""
    facade = sys.modules["tools.scripts.rule_author"]
    fn = facade.__dict__["_get_rule_details"]
    return fn(args, lang)


def _prompt_required_pair(
    name_arg: str | None, message_arg: str | None, error_msg: str
) -> tuple[str | None, str | None]:
    """批量获取 name + message 两个必填字段 (模块级 helper).

    Args:
        name_arg: name 命令行参数
        message_arg: message 命令行参数
        error_msg: 任一为空时的错误消息

    Returns:
        (name, message) 元组, 任一为空则都返回 None
    """
    name = _prompt_or_value(name_arg, "Rule name: ")
    message = _prompt_or_value(message_arg, "Message: ")
    if not name or not message:
        print(error_msg)
        return None, None
    return name, message


def cmd_init(args: argparse.Namespace) -> None:
    """Initialize a new language rule directory."""
    lang = args.lang
    lang_dir = _resolve_rules_dir() / "languages" / lang
    rules_dir = lang_dir / "rules.d"

    if rules_dir.exists() and not args.force:
        print(f"Rules already exist for '{lang}' at {rules_dir}")
        print("Use --force to overwrite")
        return

    rules_dir.mkdir(parents=True, exist_ok=True)

    # Create base anti_patterns.yml
    base = {
        "language": lang,
        "version": ">=1.0",
        "config_version": "1.0",
        "anti_patterns": [],
        "naming_conventions": [],
        "complexity": [],
    }

    with open(rules_dir / "anti_patterns.yml", "w") as f:
        yaml.dump(base, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    print(f"Initialized rule directory for '{lang}' at {rules_dir}")
    print(f"Created: {rules_dir / 'anti_patterns.yml'}")


def cmd_add_rule(args: argparse.Namespace) -> None:
    """Add a new rule to a language's rule file (V2.21 P5-11 拆分: 抽 _save_rule_file)."""
    lang = args.lang
    category = args.category

    if category not in TEMPLATES:
        print(f"Unknown category: {category}")
        print(f"Available: {', '.join(TEMPLATES.keys())}")
        return

    rules_file = _resolve_rules_dir() / "languages" / lang / "rules.d" / "anti_patterns.yml"

    if not rules_file.exists():
        print(f"Rule file not found: {rules_file}")
        print(f"Run: python rule_author.py init --lang {lang}")
        return

    with open(rules_file) as f:
        data = yaml.safe_load(f) or {}

    # Get rule details
    rule_details = _get_rule_details(args, lang)
    if not rule_details:
        return

    # Validate pattern
    if not _validate_pattern(rule_details["pattern"]):
        return

    # Check for duplicate ID
    if _check_duplicate_id(data, rule_details["id"]):
        return

    # Build and add rule
    new_rule = _build_rule(rule_details)
    if category not in data:
        data[category] = []
    data[category].append(new_rule)

    _save_rule_file(rules_file, data, rule_details, category)


def cmd_validate(args: argparse.Namespace) -> None:
    """Validate a rule YAML file (V2.21 P5-10 拆分: 抽 _load_rule_file + _summarize_validation)."""
    filepath = Path(args.file)
    data = _load_rule_file(filepath)
    if data is None:
        return

    errors = 0
    warnings = 0
    if "language" not in data:
        print("  ✗ Missing 'language' field")
        errors += 1

    for category in ["anti_patterns", "naming_conventions", "complexity"]:
        for rule in data.get(category, []):
            if not isinstance(rule, dict):
                print(f"  ✗ Rule in {category} is not a dictionary: {rule}")
                errors += 1
                continue
            rule_errors, rule_warnings = _validate_single_rule(category, rule, rule.get("id", "?"))
            errors += rule_errors
            warnings += rule_warnings

    _summarize_validation(data, errors, warnings)


def cmd_scaffold(args: argparse.Namespace) -> None:
    """Scaffold a complete rule set for a language."""
    lang = args.lang
    lang_dir = _resolve_rules_dir() / "languages" / lang
    rules_dir = lang_dir / "rules.d"
    rules_dir.mkdir(parents=True, exist_ok=True)

    for category, template in TEMPLATES.items():
        data = {
            "language": lang,
            "version": ">=1.0",
            "config_version": "1.0",
            category: [template["example"]],
        }

        filepath = rules_dir / "anti_patterns.yml"
        if filepath.exists():
            with open(filepath) as f:
                existing = yaml.safe_load(f) or {}
            existing.setdefault(category, []).append(template["example"])
            data = existing

        with open(filepath, "w") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    print(f"Scaffolded rule set for '{lang}' at {rules_dir}")
    print("  Created: anti_patterns.yml (with 1 example rule per category)")


def cmd_template(args: argparse.Namespace) -> None:
    """Show template for a category."""
    category = args.category
    if category not in TEMPLATES:
        print(f"Unknown category: {category}")
        print(f"Available: {', '.join(TEMPLATES.keys())}")
        return

    template = TEMPLATES[category]
    print(f"Category: {category}")
    print(f"Description: {template['description']}")
    print(f"Fields: {', '.join(template['fields'])}")
    print("\nExample:")
    print(yaml.dump(template["example"], default_flow_style=False))
