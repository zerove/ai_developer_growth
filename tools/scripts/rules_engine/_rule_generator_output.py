"""规则生成状态输出 helper。"""

from __future__ import annotations

from typing import TextIO


def _print_empty(_out: TextIO) -> None:
    """打印空状态 (无生成规则, 模块级 helper).

    Args:
        _out: 输出流
    """
    from tools.scripts.rules_engine import rule_generator

    _out.write("📭 No generated rules found.\n")
    _out.write(f"   Cache directory: {rule_generator.get_generated_rules_dir()}\n")
    _out.write("   Use 'adg-dev generate-rules <language> [--file sample.ext]' to generate.\n")


def _print_overview(gen_langs: list[str], _out: TextIO) -> None:
    """打印所有生成语言总览 (模块级 helper).

    Args:
        gen_langs: 已生成语言列表
        _out: 输出流
    """
    from tools.scripts.rules_engine import rule_generator

    _out.write(f"📦 Generated rules ({len(gen_langs)} languages):\n")
    for lang in gen_langs:
        rules = rule_generator.load_generated_rules(lang)
        errors = sum(1 for r in rules if r.get("severity") == "error")
        warnings = sum(1 for r in rules if r.get("severity") == "warning")
        info = sum(1 for r in rules if r.get("severity") == "info")
        _out.write(f"  {lang}: {len(rules)} rules ({errors}e/{warnings}w/{info}i)\n")


def _print_language_details(language: str, _out: TextIO) -> None:
    """打印单语言规则详情 (含 icon, 模块级 helper).

    Args:
        language: 目标语言
        _out: 输出流
    """
    from tools.scripts.rules_engine import rule_generator

    rules = rule_generator.load_generated_rules(language)
    if rules:
        _out.write(f"\n  Details for '{language}':\n")
        for r in rules:
            icon = {"error": "🔴", "warning": "🟡", "info": "ℹ️"}.get(r.get("severity", ""), "•")
            _out.write(f"    {icon} [{r.get('id', '')}] {r.get('message', '')}\n")
    else:
        _out.write(f"\n  No generated rules for '{language}'\n")
