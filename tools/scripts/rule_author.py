#!/usr/bin/env python3
"""Rule Authoring CLI (#6): interactive rule creation with validation.

门面（ADR-140）：实现逐字拆至 _rule_author_templates/_rule_author_scaffold/
_rule_author_details，本模块仅保留原模块路径、活属性 _rules_dir、再导出面与 main。
内部命令经门面解析 _get_rule_details/_prompt_required_pair/TEMPLATES 等保替身面。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path  # noqa: F401

import yaml  # noqa: F401

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._common import handle_error  # noqa: E402
from tools.scripts._common import rules_dir as _rules_dir  # noqa: E402
from tools.scripts._rule_author_details import _get_rule_details as _get_rule_details
from tools.scripts._rule_author_helpers import _build_rule as _build_rule
from tools.scripts._rule_author_helpers import _load_rule_file as _load_rule_file
from tools.scripts._rule_author_helpers import _prompt_or_value as _prompt_or_value
from tools.scripts._rule_author_helpers import _prompt_required as _prompt_required
from tools.scripts._rule_author_helpers import _save_rule_file as _save_rule_file
from tools.scripts._rule_author_helpers import _summarize_validation as _summarize_validation
from tools.scripts._rule_author_helpers import _validate_single_rule as _validate_single_rule
from tools.scripts._rule_author_scaffold import _prompt_required_pair as _prompt_required_pair
from tools.scripts._rule_author_scaffold import cmd_add_rule as cmd_add_rule
from tools.scripts._rule_author_scaffold import cmd_init as cmd_init
from tools.scripts._rule_author_scaffold import cmd_scaffold as cmd_scaffold
from tools.scripts._rule_author_scaffold import cmd_template as cmd_template
from tools.scripts._rule_author_scaffold import cmd_validate as cmd_validate
from tools.scripts._rule_author_templates import CATEGORY_TYPES as CATEGORY_TYPES
from tools.scripts._rule_author_templates import SEVERITY_LEVELS as SEVERITY_LEVELS
from tools.scripts._rule_author_templates import TEMPLATES as TEMPLATES
from tools.scripts._rule_author_validate import _check_duplicate_id as _check_duplicate_id
from tools.scripts._rule_author_validate import _validate_pattern as _validate_pattern

__all__ = [
    "CATEGORY_TYPES",
    "SEVERITY_LEVELS",
    "TEMPLATES",
    "_build_rule",
    "_check_duplicate_id",
    "_get_rule_details",
    "_load_rule_file",
    "_prompt_or_value",
    "_prompt_required",
    "_prompt_required_pair",
    "_rules_dir",
    "_save_rule_file",
    "_summarize_validation",
    "_validate_pattern",
    "_validate_single_rule",
    "cmd_add_rule",
    "cmd_init",
    "cmd_scaffold",
    "cmd_template",
    "cmd_validate",
    "main",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Rule Authoring CLI: create and validate rules")
    sub = parser.add_subparsers(dest="command")

    init_p = sub.add_parser("init", help="Initialize rule directory")
    init_p.add_argument("--lang", type=str, required=True, help="Language name")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing")

    add_p = sub.add_parser("add-rule", help="Add a new rule")
    add_p.add_argument("--lang", type=str, required=True, help="Language")
    add_p.add_argument("--category", type=str, required=True, choices=list(TEMPLATES.keys()))
    add_p.add_argument("--id", type=str, help="Rule ID")
    add_p.add_argument("--name", type=str, help="Rule name")
    add_p.add_argument("--severity", type=str, choices=SEVERITY_LEVELS)
    add_p.add_argument("--pattern", type=str, help="Regex pattern")
    add_p.add_argument("--message", type=str, help="Rule message")
    add_p.add_argument("--fix-hint", type=str, help="Fix hint")

    val_p = sub.add_parser("validate", help="Validate rule file")
    val_p.add_argument("--file", type=str, required=True, help="YAML file to validate")

    sc_p = sub.add_parser("scaffold", help="Scaffold rule set")
    sc_p.add_argument("--lang", type=str, required=True, help="Language name")

    tmpl_p = sub.add_parser("template", help="Show category template")
    tmpl_p.add_argument("--category", type=str, required=True, choices=list(TEMPLATES.keys()))

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    try:
        commands = {
            "init": cmd_init,
            "add-rule": cmd_add_rule,
            "validate": cmd_validate,
            "scaffold": cmd_scaffold,
            "template": cmd_template,
        }

        commands[args.command](args)
        return 0
    except Exception as e:  # noqa: BLE001 -- CLI 顶层命令分发边界，失败经 handle_error 转 exit 1
        handle_error(e, script="rule_author")
        return 1


if __name__ == "__main__":
    sys.exit(main())
