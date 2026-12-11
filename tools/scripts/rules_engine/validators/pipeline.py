"""Core validation pipeline: detect language → load rules → validate → report.

Extracted from validate_language_rules.py for modularity.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from tools.scripts._common import EXTENSION_MAP as EXTENSION_MAP
from tools.scripts._common import detect_language_from_file as detect_language_from_file

# Rule cache
# ADR-092: 别名引擎 rule_loader 的内存缓存对象（同一 dict 对象），
# 使 pipeline.load_rules 委托后缓存即引擎缓存，旧导入面 _RULE_CACHE 仍可用。
from tools.scripts.rules_engine.rule_loader import _RULE_CACHE as _RULE_CACHE

from ..ast_semantic import run_ast_semantic_rules
from ..regex_cache import guard_pattern
from ._pipeline_rule_merge import (
    _is_rule_excluded,
)
from ._pipeline_rule_merge import (
    _merge_common_rules as _merge_common_rules,
)
from ._pipeline_rule_merge import (
    _merge_rules as _merge_rules,
)
from .models import Issue, ValidationResult

# ADR-092: EXTENSION_MAP 别名 _common 唯一映射（原 42 条子集退役，
# .c/.fs/.vb/.cljc/.f95/.nasm/.psm1/.lhs 等现与全仓探测一致）。


def check_anti_patterns(lines: list[str], rules: dict[str, Any], filepath: str) -> list[Issue]:
    """Check code lines against regex anti-patterns (V2.21 P5-61 拆分: 抽 _is_rule_excluded + _check_pattern_against_lines)."""
    issues: list[Issue] = []
    if Path(filepath).name in {
        "rule_editor.py",
        "fix_heuristics.py",
        "ai_quality_gate.py",
        "auto_fix.py",
    }:
        return issues
    anti_patterns = rules.get("anti_patterns", [])
    filename = Path(filepath).name

    for pattern_def in anti_patterns:
        if _is_rule_excluded(pattern_def, filename, filepath):
            continue
        issues.extend(_check_pattern_against_lines(lines, pattern_def, filepath))
    return issues


def _check_pattern_against_lines(lines: list[str], pattern_def: dict[str, Any], filepath: str) -> list[Issue]:
    """对单条 pattern 扫描所有行 (跳过注释, 模块级 helper).

    Args:
        lines: 源码行列表
        pattern_def: pattern 定义
        filepath: 文件路径

    Returns:
        Issue 列表
    """
    issues: list[Issue] = []
    # 自定义规则的 pattern 来自仓库内的 .adg/rules.yml / .ai-rules/*.yml, 在 PR 场景下
    # 由外部贡献者控制。未经灾难性回溯检测直接编译, 可被 (a|aa)+$ 之类模式挂死
    # (ReDoS)。anti_pattern_checker 走的是带 get_dangerous 防护的路径, 此处原先不是。
    if guard_pattern(pattern_def["pattern"], "validators/pipeline"):
        return issues
    regex = re.compile(pattern_def["pattern"])
    exclude_patterns = [pattern for pattern in pattern_def.get("exclude_patterns", []) if isinstance(pattern, str)]
    for line_num, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("//"):
            continue
        if any(
            not guard_pattern(exclude, "exclude_patterns") and re.search(exclude, line) for exclude in exclude_patterns
        ):
            continue
        match = regex.search(line)
        if match:
            issues.append(
                Issue(
                    rule_id=pattern_def["id"],
                    severity=pattern_def.get("severity", "warning"),
                    category=pattern_def.get("category", "general"),
                    file=filepath,
                    line=line_num,
                    column=match.start() + 1,
                    message=pattern_def.get("message", "Anti-pattern detected"),
                    fix_hint=pattern_def.get("fix_hint", ""),
                )
            )
    return issues


def load_rules(language: str, framework_dir: Path | None = None) -> dict[str, Any]:
    """Load YAML rules for a given language (ADR-092: 委托引擎 rule_loader 单源).

    保留同名与签名供 validate_file 及既有导入面零改动。原自有实现在语言
    缺文件时返回 2 条 embedded 规则并跳过 common 合并；引擎回退链为
    语言 YAML → 生成规则 → universal+common，行为以引擎为准。
    """
    from tools.scripts.rules_engine.rule_loader import load_rules as _engine_load_rules

    return _engine_load_rules(language, framework_dir)


def _rules_hash(language: str, framework_dir: Path | None = None) -> str:
    """Hash language rules plus common security rules (ADR-092: 委托引擎)."""
    from tools.scripts.rules_engine.rule_loader import _rules_hash as _engine_hash

    return _engine_hash(language, framework_dir)


def _load_common_rules(framework_dir: Path) -> dict[str, Any]:
    """Load common cross-language rules (ADR-092: 委托引擎)."""
    from tools.scripts.rules_engine.rule_loader import _load_common_rules as _engine_common

    return _engine_common(framework_dir)


def load_custom_rules(project_dir: Path) -> dict[str, Any]:
    """Load custom rules (ADR-092: 委托引擎三来源实现).

    原 pipeline 实现只读 .ai-rules/；引擎另读 ~/.config/adg/rules.yml
    与 .adg/rules.yml。行为变化见 ADR-092 后果项。
    """
    from tools.scripts.rules_engine.rule_loader import load_custom_rules as _engine_custom

    return _engine_custom(project_dir)


def _merge_custom_rule_file(rule_file: Path, custom: dict[str, Any]) -> None:
    """Load and merge a single custom rule file (ADR-092: 委托引擎单文件合并)."""
    from tools.scripts.rules_engine.rule_loader import _load_single_custom_file

    _load_single_custom_file(rule_file, custom)


def _get_embedded_rules(language: str) -> dict[str, Any]:
    """Fallback embedded rules (ADR-092: 委托引擎同名实现, 保留导入面)."""
    from tools.scripts.rules_engine.rule_loader import _get_embedded_rules as _engine_embedded

    return _engine_embedded(language)


def validate_file(
    filepath: Path,
    language: str,
    custom_rules: dict[str, Any] | None = None,
) -> ValidationResult:
    """Validate a single file against language rules."""
    result = ValidationResult(file=str(filepath), language=language)

    try:
        lines = filepath.read_text(encoding="utf-8", errors="replace").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        result.issues.append(
            Issue(
                rule_id="read-error",
                severity="error",
                category="io",
                file=str(filepath),
                line=0,
                message=f"Cannot read file: {e}",
            )
        )
        return result

    result.lines_checked = len(lines)
    rules = load_rules(language)

    if custom_rules and (custom_rules.get("anti_patterns") or custom_rules.get("thresholds")):
        rules = _merge_rules(rules, custom_rules)

    # 1. Regex anti-pattern checks
    from tools.scripts.complexity_analyzer import check_thresholds
    from tools.scripts.naming_analyzer import check_naming_conventions

    anti_issues = check_anti_patterns(lines, rules, str(filepath))
    pattern_map = {p["id"]: p for p in rules.get("anti_patterns", [])}
    for issue in anti_issues:
        rule_def = pattern_map.get(issue.rule_id, {})
        if "fix_replacement" in rule_def:
            issue.fix_replacement = rule_def["fix_replacement"]
    result.issues.extend(anti_issues)

    # 2. Naming convention checks
    result.issues.extend(check_naming_conventions(lines, rules, str(filepath)))

    # 3. Threshold checks
    result.issues.extend(check_thresholds(lines, rules, str(filepath)))

    # 4. Language-specific AST checks
    if language == "python":
        from tools.scripts.complexity_analyzer import check_python_ast

        result.issues.extend(check_python_ast(str(filepath), lines))

        # AST 语义检查: bare-raise 的 except 块判定 (正则无法表达)
        # D-01: 统一入口 (与 rules_engine/checker.py、adg_cli/check.py 共用)
        result.issues.extend(run_ast_semantic_rules(str(filepath), lines, language))

    # 5. 豁免过滤: 行级 noqa + 文件级 ignored-rules.toml (与 checker.check_file 同源)
    from tools.scripts.rules_engine.checker import _filter_suppressed_issues

    result.issues = _filter_suppressed_issues(filepath, result.issues, lines)

    return result


def validate_directory(
    dirpath: Path,
    language: str | None = None,
    exclude: list[str] | None = None,
    custom_rules: dict[str, Any] | None = None,
) -> list[ValidationResult]:
    """Validate all supported files in a directory."""
    results: list[ValidationResult] = []
    exclude = exclude or [
        "node_modules",
        "target",
        "vendor",
        ".git",
        "__pycache__",
        ".venv",
    ]

    for filepath in sorted(dirpath.rglob("*")):
        if not filepath.is_file():
            continue

        if any(ex in filepath.parts for ex in exclude):
            continue

        file_lang = language or detect_language_from_file(filepath)
        if file_lang is None:
            continue

        results.append(validate_file(filepath, file_lang, custom_rules=custom_rules))

    return results
