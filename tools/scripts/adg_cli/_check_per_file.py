"""逐文件检查域真源（check.py 拆分）：单文件入口、AST 语义、复杂度与 pattern 扫描。

由门面 check.py 再导出全部符号；``guard_pattern`` 调用点经门面解析
（ADR-103），以保住测试对门面 ``guard_pattern`` 属性的替换面。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts.adg_cli._check_collect import _match_pattern
from tools.scripts.adg_cli._check_line_scan import (
    _enclosing_rust_fn_returns_option,
    _has_rust_doc_comment_before,
    _question_mark_has_error_context,
    _scan_line_by_line,
)
from tools.scripts.adg_cli.core import (
    SKIP_EXTENSIONS,
    Issue,
    _make_issue,
    _severity_rank,
)
from tools.scripts.rules_engine.regex_cache import guard_pattern as guard_pattern

if TYPE_CHECKING:
    pass


def _facade() -> Any:
    """解析门面模块（ADR-103 解析器模式）：经门面读取被替换属性。"""
    facade = sys.modules.get("tools.scripts.adg_cli.check")
    if facade is not None:
        return facade
    return sys.modules[__name__]


def _check_ast_semantic(
    filepath: Path,
    lines: list[str],
    severity_filter: str | None,
) -> list[Issue]:
    """AST 语义检查: bare-raise 的 except 块判定 (正则无法表达)。"""
    if filepath.suffix != ".py":
        return []

    from tools.scripts.rules_engine.ast_semantic import run_ast_semantic_rules

    result: list[Issue] = []
    for ast_issue in run_ast_semantic_rules(str(filepath), lines, "python"):
        if severity_filter and _severity_rank(ast_issue.severity) > _severity_rank(severity_filter):
            continue
        result.append(
            Issue(
                rule_id=ast_issue.rule_id,
                severity=ast_issue.severity,
                category=ast_issue.category,
                file=str(filepath),
                line=ast_issue.line,
                column=ast_issue.column,
                message=ast_issue.message,
                fix_hint=ast_issue.fix_hint,
            )
        )
    return result


def _check_python_complexity(
    filepath: Path,
    lines: list[str],
    severity_filter: str | None,
    max_cc: int,
) -> list[Issue]:
    """圈复杂度门禁: cc >= max_cc 的函数报 error (adg check --complexity)."""
    if filepath.suffix != ".py":
        return []

    import ast

    from tools.scripts.complexity_analyzer import calc_cyclomatic_complexity

    result: list[Issue] = []
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return result

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        complexity = calc_cyclomatic_complexity(node)
        if complexity < max_cc:
            continue
        result.append(
            Issue(
                rule_id="py-ast-complexity",
                severity="error",
                category="readability",
                file=str(filepath),
                line=node.lineno,
                column=getattr(node, "col_offset", 0) + 1,
                message=f"Function '{node.name}' has cyclomatic complexity {complexity} (max {max_cc})",
                fix_hint="Refactor into smaller functions",
            )
        )
    return result


def check_file(filepath: Path, rules: dict[str, Any], severity_filter: str | None = None) -> list[Issue]:
    """Check a single file against rules."""
    issues: list[Issue] = []

    if not filepath.exists() or filepath.stat().st_size == 0:
        return issues

    # Skip generated/minified files
    if filepath.suffix in SKIP_EXTENSIONS or filepath.name.endswith(".min.js"):
        return issues

    try:
        content = filepath.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return issues

    lines = content.split("\n")

    issues.extend(_check_anti_patterns(filepath, content, lines, rules, severity_filter))
    issues.extend(_check_ast_semantic(filepath, lines, severity_filter))

    return issues


def _check_anti_patterns(
    filepath: Path,
    content: str,
    lines: list[str],
    rules: dict[str, Any],
    severity_filter: str | None,
) -> list[Issue]:
    """对文件运行所有 anti-pattern 检查 (模块级 helper)."""
    issues: list[Issue] = []
    for pattern_def in rules.get("anti_patterns", []):
        if pattern_def.get("enabled") is False:
            continue
        severity = pattern_def.get("severity", "warning")
        if severity_filter and _severity_rank(severity) > _severity_rank(severity_filter):
            continue
        issues.extend(_check_pattern(filepath, content, lines, pattern_def))
    return issues


def _check_pattern(filepath: Path, content: str, lines: list[str], pattern_def: dict[str, Any]) -> list[Issue]:
    """Check a single pattern against file content (V2.21 P5-22 拆分: 抽 _is_pattern_excluded + _scan_multiline + _scan_line_by_line)."""
    issues: list[Issue] = []
    pattern = pattern_def.get("pattern", "")
    if not pattern:
        return issues
    if _is_pattern_excluded(filepath, content, pattern_def):
        return []

    flags = re.IGNORECASE if pattern_def.get("ignore_case", False) else 0
    is_multiline = ("\n" in pattern or "\\n" in pattern) or pattern_def.get("multiline", False)

    if is_multiline:
        _scan_multiline(filepath, content, pattern, flags, pattern_def, issues)
    elif pattern_def.get("id") == "rs-missing-doc-comments":
        doc_issues: list[Issue] = []
        _scan_line_by_line(filepath, lines, pattern, flags, pattern_def, doc_issues)
        for issue in doc_issues:
            if not _has_rust_doc_comment_before(lines, issue.line):
                issues.append(issue)
    elif pattern_def.get("id") == "rs-missing-error-context":
        error_issues: list[Issue] = []
        _scan_line_by_line(filepath, lines, pattern, flags, pattern_def, error_issues)
        for issue in error_issues:
            source_line = lines[issue.line - 1] if 0 < issue.line <= len(lines) else ""
            match_text = source_line[issue.column - 1] if 0 < issue.column <= len(source_line) else ""
            if match_text == "?":
                if _enclosing_rust_fn_returns_option(lines, issue.line):
                    continue
                if _question_mark_has_error_context(source_line, issue.column):
                    continue
            issues.append(issue)
    else:
        _scan_line_by_line(filepath, lines, pattern, flags, pattern_def, issues)
    return issues


def _is_pattern_excluded(filepath: Path, content: str, pattern_def: dict[str, Any]) -> bool:
    """检查 pattern 是否被 exclude_files/exclude_patterns 排除 (模块级 helper).

    Args:
        filepath: 文件路径
        content: 文件内容
        pattern_def: pattern 定义

    Returns:
        True 表示已排除 (跳过匹配)
    """
    for exclude in pattern_def.get("exclude_files", []):
        if _match_pattern(filepath, exclude):
            return True
    for exclude in pattern_def.get("exclude_patterns", []):
        if _facade().guard_pattern(exclude, "exclude_patterns"):
            continue
        if re.search(exclude, content):
            return True
    return False


def _scan_multiline(
    filepath: Path,
    content: str,
    pattern: str,
    flags: int,
    pattern_def: dict[str, Any],
    issues: list[Issue],
) -> None:
    """多行模式扫描 (模块级 helper, 追加 issue).

    Args:
        filepath: 文件路径
        content: 完整内容
        pattern: 正则 pattern
        flags: re flags
        pattern_def: pattern 定义
        issues: 追加目标 list
    """
    try:
        if _facade().guard_pattern(pattern, "main/multiline"):
            return
        for match in re.finditer(pattern, content, flags | re.MULTILINE):
            line_num = content[: match.start()].count("\n") + 1
            issues.append(_make_issue(filepath, line_num, 0, pattern_def))
    except re.error:
        pass
