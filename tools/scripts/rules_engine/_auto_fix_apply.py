"""Auto-fix apply helpers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .models import FixResult


def _flag_only_fixes(
    filepath: Path,
    content: str,
    rule_id: str,
    pattern: str,
    description: str,
) -> list[FixResult]:
    """Find flag-only issues that cannot be auto-fixed."""
    results: list[FixResult] = []
    for match in re.finditer(pattern, content, re.MULTILINE):
        line_num = content[: match.start()].count("\n") + 1
        results.append(
            FixResult(
                file=str(filepath),
                rule_id=rule_id,
                line=line_num,
                original=match.group(),
                fixed="[MANUAL FIX REQUIRED]",
                description=description,
            )
        )
    return results


def _apply_replacement(
    filepath: Path,
    content: str,
    original_content: str,
    rule_id: str,
    pattern: str,
    replacement: str,
    description: str,
) -> tuple[str, list[FixResult]]:
    """Apply regex replacement and return updated content + results."""
    results: list[FixResult] = []
    new_content, count = re.subn(pattern, replacement, content, flags=re.MULTILINE)
    if count == 0:
        return content, results

    for match in re.finditer(pattern, original_content, re.MULTILINE):
        line_num = original_content[: match.start()].count("\n") + 1
        fixed_line = re.sub(pattern, replacement, match.group(), count=1)
        results.append(
            FixResult(
                file=str(filepath),
                rule_id=rule_id,
                line=line_num,
                original=match.group(),
                fixed=fixed_line,
                description=description,
            )
        )
    return new_content, results


def _apply_rule_to_content(
    filepath: Path,
    content: str,
    original_content: str,
    rule_id: str,
    fix_config: dict[str, Any],
) -> tuple[str, list[FixResult]]:
    """应用单条规则到 content, 返回新 content + results (模块级 helper).

    Args:
        filepath: 文件路径
        content: 当前内容
        original_content: 原始内容 (用于比较)
        rule_id: 规则 ID
        fix_config: 规则配置 (含 pattern/replacement/description)

    Returns:
        (new_content, new_results) 元组
    """
    pattern = fix_config["pattern"]
    replacement = fix_config.get("replacement")
    description = fix_config["description"]

    if replacement is None:
        new_results = _flag_only_fixes(filepath, content, rule_id, pattern, description)
        return content, new_results
    return _apply_replacement(filepath, content, original_content, rule_id, pattern, replacement, description)
