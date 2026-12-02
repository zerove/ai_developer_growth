"""Naming convention analysis for language rules validation.

Multi-language identifier extraction and naming convention checking.
Extracted from validate_language_rules.py for modularity.

Supports: Python, TypeScript, Rust, Go, Java, Kotlin, C#, PHP, Ruby,
C++, Swift, Scala, Elixir, Lua, JavaScript, Zig, R, Clojure, Haskell.
"""

from __future__ import annotations

import re
from typing import Any

from ._common import rule_id_prefix as _rule_id_prefix
from ._naming_patterns import _KEYWORDS as _KEYWORDS
from ._naming_patterns import _PATTERNS as _PATTERNS
from .rules_engine.models import Issue
from .rules_engine.regex_cache import guard_pattern


def _check_filename(filepath: str, language: str, naming: dict[str, Any]) -> list[Issue]:
    """Check filename against naming convention."""
    issues: list[Issue] = []
    file_rule = naming.get("file", {})
    if file_rule and "pattern" in file_rule:
        # naming 规则来自规则配置 (PR 场景可被贡献者控制), 未守卫的 pattern
        # 可用 (a|aa)+$ 之类结构挂死检查进程
        if guard_pattern(file_rule["pattern"], "naming/file"):
            return issues
        filename = filepath.rsplit("/", 1)[-1] if "/" in filepath else filepath
        if not re.match(file_rule["pattern"], filename):
            issues.append(
                Issue(
                    rule_id=f"{_rule_id_prefix(language)}-naming-file",
                    severity="warning",
                    category="naming",
                    file=filepath,
                    line=0,
                    message=file_rule.get("message", f"File name '{filename}' violates naming convention"),
                )
            )
    return issues


def _check_identifier_kind(
    lines: list[str], language: str, kind: str, kind_rule: dict[str, Any], filepath: str
) -> list[Issue]:
    """Check a single kind of identifier (function, class, etc.) against naming convention."""
    issues: list[Issue] = []

    if not kind_rule or "pattern" not in kind_rule:
        return issues

    if guard_pattern(kind_rule["pattern"], f"naming/{kind}"):
        return issues

    regex = re.compile(kind_rule["pattern"])
    exceptions = kind_rule.get("exceptions", [])

    for line_num, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("//"):
            continue

        identifiers = extract_identifiers(stripped, kind, language)

        for ident in identifiers:
            if ident in exceptions:
                continue
            if not regex.match(ident):
                issues.append(
                    Issue(
                        rule_id=f"{_rule_id_prefix(language)}-naming-{kind}",
                        severity="info",
                        category="naming",
                        file=filepath,
                        line=line_num,
                        message=kind_rule.get("message", f"'{ident}' violates {kind} naming convention"),
                    )
                )

    return issues


def check_naming_conventions(lines: list[str], rules: dict[str, Any], filepath: str) -> list[Issue]:
    """Check naming conventions based on language rules."""
    issues: list[Issue] = []
    naming = rules.get("naming", {})
    language = rules.get("language", "")

    # Check filename
    issues.extend(_check_filename(filepath, language, naming))

    # Check function/class/variable names in code
    kinds = [
        "function",
        "class",
        "struct",
        "enum",
        "constant",
        "interface",
        "module",
        "trait",
        "package",
    ]
    for kind in kinds:
        kind_rule = naming.get(kind, {})
        issues.extend(_check_identifier_kind(lines, language, kind, kind_rule, filepath))

    return issues


# ──────────────────────────────────────────────────────────
# Language-specific identifier extraction
# ──────────────────────────────────────────────────────────


def extract_identifiers(line: str, kind: str, language: str) -> list[str]:
    """Extract identifiers from a line (V2.21 P5-15 拆分: 抽 _resolve_pattern_key + _apply_name_filter)."""
    pattern_key = _resolve_pattern_key(language, kind)
    if pattern_key not in _PATTERNS:
        return []

    m = re.match(_PATTERNS[pattern_key], line)
    if not m:
        return []
    name = m.group(1)
    return _apply_name_filter(name, language, kind)


def _resolve_pattern_key(language: str, kind: str) -> tuple[str, str]:
    """解析 (lang, kind) 模式 key, 处理 ts → typescript 别名 (模块级 helper).

    Args:
        language: 语言标识
        kind: 标识类型 (class/function/variable/...)

    Returns:
        解析后的 (lang_key, kind) 元组
    """
    pattern_key = (language, kind)
    if pattern_key in _PATTERNS:
        return pattern_key
    aliases: dict[str, str] = {"ts": "typescript"}
    alt = aliases.get(language)
    if alt and (alt, kind) in _PATTERNS:
        return (alt, kind)
    return pattern_key


def _apply_name_filter(name: str, language: str, kind: str) -> list[str]:
    """对识别出的 name 应用语言特定过滤 (模块级 helper).

    Args:
        name: 原始 name
        language: 语言
        kind: 标识类型

    Returns:
        [name] 或 []
    """
    # For elixir, take last component of dotted name
    if language == "elixir" and kind == "class":
        name = name.split(".")[-1]
    # For lua, take last component of dotted name
    if language == "lua" and kind == "function":
        name = name.split(".")[-1]
    # For java/csharp/cpp/javascript, exclude keywords
    if language in _KEYWORDS and kind == "function" and name in _KEYWORDS[language]:
        return []
    return [name]
