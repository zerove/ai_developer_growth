"""Complexity and threshold analysis for language rules validation.

Extracted from validate_language_rules.py for modularity.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from ._common import rule_id_prefix as _rule_id_prefix
from ._complexity_python_ast import (
    calc_cyclomatic_complexity as calc_cyclomatic_complexity,
)
from ._complexity_python_ast import (
    check_python_ast as check_python_ast,
)

# Issue 取规范模型 (rules_engine.models), 不从 validate_language_rules 导入:
# 后者会导入本模块 (function-level), 从那里取 Issue 会形成循环依赖。
from .rules_engine.models import Issue


def _check_line_length(lines: list[str], filepath: str, language: str, max_line: int) -> list[Issue]:
    """Check line length threshold."""
    issues: list[Issue] = []
    for line_num, line in enumerate(lines, 1):
        if len(line.rstrip()) > max_line:
            issues.append(
                Issue(
                    rule_id=f"{_rule_id_prefix(language)}-threshold-line-length",
                    severity="info",
                    category="readability",
                    file=filepath,
                    line=line_num,
                    message=f"Line length {len(line.rstrip())} exceeds {max_line}",
                )
            )
    return issues


def _check_file_length(lines: list[str], filepath: str, language: str, max_file: int) -> list[Issue]:
    """Check file length threshold."""
    issues: list[Issue] = []
    if len(lines) > max_file:
        issues.append(
            Issue(
                rule_id=f"{_rule_id_prefix(language)}-threshold-file-length",
                severity="warning",
                category="readability",
                file=filepath,
                line=0,
                message=f"File has {len(lines)} lines (max {max_file})",
            )
        )
    return issues


def _check_function_length(
    func_lines: list[tuple[str, int, int]],
    filepath: str,
    language: str,
    max_func: int,
    max_nest: int,
    lines: list[str],
) -> list[Issue]:
    """Check function length and nesting depth thresholds."""
    issues: list[Issue] = []
    for func_name, start, end in func_lines:
        length = end - start + 1
        if length > max_func:
            issues.append(
                Issue(
                    rule_id=f"{_rule_id_prefix(language)}-threshold-func-length",
                    severity="warning",
                    category="readability",
                    file=filepath,
                    line=start,
                    message=f"Function '{func_name}' is {length} lines (max {max_func})",
                )
            )

        depth = max_nesting_depth(lines[start - 1 : end], language)
        if depth > max_nest:
            issues.append(
                Issue(
                    rule_id=f"{_rule_id_prefix(language)}-threshold-nesting",
                    severity="warning",
                    category="readability",
                    file=filepath,
                    line=start,
                    message=f"Function '{func_name}' has nesting depth {depth} (max {max_nest})",
                )
            )
    return issues


def check_thresholds(lines: list[str], rules: dict[str, Any], filepath: str) -> list[Issue]:
    """Check quantitative thresholds."""
    issues: list[Issue] = []
    thresholds = rules.get("thresholds", {})
    language = rules.get("language", "")

    max_line = thresholds.get("max_line_length", 120)
    max_file = thresholds.get("max_file_length", 500)
    max_func = thresholds.get("max_function_length", 50)
    max_nest = thresholds.get("max_nesting_depth", 4)

    issues.extend(_check_line_length(lines, filepath, language, max_line))
    issues.extend(_check_file_length(lines, filepath, language, max_file))

    func_lines = extract_function_lines(lines, language)
    issues.extend(_check_function_length(func_lines, filepath, language, max_func, max_nest, lines))

    return issues


def extract_function_lines(lines: list[str], language: str) -> list[tuple[str, int, int]]:
    """Extract function name, start line, end line (V2.21 P5-12 拆分: 抽 _extract_python_functions + _extract_regex_functions)."""
    if language == "python":
        return _extract_python_functions(lines)
    if language in ("typescript", "ts", "rust", "go"):
        return _extract_regex_functions(lines, language)
    return []


def _extract_python_functions(lines: list[str]) -> list[tuple[str, int, int]]:
    """从 Python AST 提取函数名+行号范围 (模块级 helper).

    Args:
        lines: 源码行列表

    Returns:
        (name, start, end) 元组列表
    """
    functions: list[tuple[str, int, int]] = []
    try:
        tree = ast.parse("\n".join(lines))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                start = node.lineno
                end = getattr(node, "end_lineno", start + 50)
                functions.append((node.name, start, end))
    except SyntaxError:
        pass
    return functions


def _extract_regex_functions(lines: list[str], language: str) -> list[tuple[str, int, int]]:
    """用正则从非 Python 源码提取函数名+估算行号 (模块级 helper).

    Args:
        lines: 源码行列表
        language: typescript/rust/go

    Returns:
        (name, start, end) 元组列表
    """
    patterns: dict[str, list[str]] = {
        "typescript": [
            r"(?:export\s+)?(?:async\s+)?function\s+(\w+)",
            r"(?:const|let)\s+(\w+)\s*=\s*(?:async\s+)?\(",
        ],
        "rust": [r"(?:pub\s+)?(?:async\s+)?fn\s+(\w+)"],
        "go": [r"func\s+(?:\([^)]+\)\s+)?(\w+)"],
    }
    functions: list[tuple[str, int, int]] = []
    content = "\n".join(lines)
    for pattern in patterns.get(language, []):
        for match in re.finditer(pattern, content):
            name = match.group(1)
            start = "\n".join(lines[: match.start()]).count("\n") + 1
            # Estimate end by finding next top-level definition
            end = min(start + 50, len(lines))
            functions.append((name, start, end))
    return functions


def max_nesting_depth(lines: list[str], language: str = "") -> int:
    """Calculate maximum nesting depth from lines."""
    if language == "python":
        return _max_python_indent_depth(lines)

    max_depth = 0
    current_depth = 0
    for line in lines:
        stripped = line.strip()
        for ch in stripped:
            if ch in "({[":
                current_depth += 1
                max_depth = max(max_depth, current_depth)
            elif ch in ")}]":
                current_depth = max(0, current_depth - 1)
    return max_depth


def _max_python_indent_depth(lines: list[str]) -> int:
    """Calculate max nesting depth for Python using indentation."""
    max_depth = 0
    for line in lines:
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(stripped)
        depth = indent // 4  # 4-space indentation
        max_depth = max(max_depth, depth)
    return max_depth


# ──────────────────────────────────────────────────────────
# Python AST checks
# ──────────────────────────────────────────────────────────
