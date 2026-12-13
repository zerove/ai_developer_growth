"""Auto-fix engine: applies regex-based code fixes from YAML configuration.

Supports Python, JavaScript, TypeScript, and Rust auto-fixes.
Reads fix patterns from tools/fix_engine/fixes.yml and applies them to files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ._auto_fix_apply import _apply_replacement as _apply_replacement
from ._auto_fix_apply import _apply_rule_to_content as _apply_rule_to_content
from ._auto_fix_apply import _flag_only_fixes as _flag_only_fixes
from ._auto_fix_format import _format_text as _format_text
from ._auto_fix_format import _summarize as _summarize
from ._auto_fix_format import format_fix_results as format_fix_results
from ._auto_fix_language import detect_language as detect_language
from ._auto_fix_patterns import FIX_PATTERNS as FIX_PATTERNS
from ._auto_fix_patterns import LANG_MAP as LANG_MAP
from ._auto_fix_scan import _resolve_file_lang as _resolve_file_lang
from ._auto_fix_verify import _verify_syntax as _verify_syntax
from .models import FixResult

__all__ = [
    "FAILED_WRITE_RULE_IDS",
    "FIX_PATTERNS",
    "LANG_MAP",
    "_apply_replacement",
    "_apply_rule_to_content",
    "_flag_only_fixes",
    "_format_text",
    "_resolve_file_lang",
    "_summarize",
    "_verify_syntax",
    "_write_if_changed",
    "apply_fixes",
    "apply_fixes_to_directory",
    "detect_language",
    "format_fix_results",
    "load_fix_patterns",
]

# ADR-072: 表示"工具没能完成写盘"的结果 ID。CLI 用它决定退出码,
# 故必须定义在**生产方**, 由消费方 import —— 两边各写一个字面量
# 就等于留了一处会悄悄漂移的重复。
#
# 刻意**不含** flag-only 规则的 MANUAL FIX REQUIRED: 那是"建议人工
# 处理"的正常产物, 把退出码一并弄成非零会让既有 CI 长期红。
FAILED_WRITE_RULE_IDS: frozenset[str] = frozenset({"syntax-check-rejected", "write-failed"})


def load_fix_patterns(language: str | None = None) -> dict[str, dict[str, Any]]:
    """Load fix patterns, optionally filtered by language.

    Args:
        language: Language key (python, javascript, etc.). None for all.

    Returns:
        Dict of rule_id -> fix config.
    """
    if language and language in FIX_PATTERNS:
        return FIX_PATTERNS[language]

    # Merge all patterns
    all_patterns: dict[str, dict[str, Any]] = {}
    for lang_patterns in FIX_PATTERNS.values():
        all_patterns.update(lang_patterns)
    return all_patterns


def apply_fixes(
    filepath: Path,
    *,
    language: str | None = None,
    dry_run: bool = False,
    fix_ids: list[str] | None = None,
) -> list[FixResult]:
    """Apply auto-fixes to a file (V2.21 P5-50 拆分: 抽 _apply_rule_to_content + _write_if_changed).

    Args:
        filepath: File to fix.
        language: Language override (auto-detected if None).
        dry_run: If True, report fixes without applying.
        fix_ids: Only apply these specific rule IDs. None for all.

    Returns:
        List of FixResult for each fix applied/suggested.
    """
    lang = language or detect_language(filepath)
    if not lang or lang not in FIX_PATTERNS:
        return []

    try:
        content = filepath.read_text(encoding="utf-8")
    except (UnicodeDecodeError, FileNotFoundError):
        return []

    original_content = content
    results: list[FixResult] = []

    for rule_id, fix_config in FIX_PATTERNS[lang].items():
        if fix_ids and rule_id not in fix_ids:
            continue
        content, new_results = _apply_rule_to_content(filepath, content, original_content, rule_id, fix_config)
        results.extend(new_results)

    # ADR-072: 写盘可能被语法自检拒绝。此时**丢弃**此前累积的
    # auto-fix 结果, 只保留那条如实说明的拒绝记录 —— 否则汇总会
    # 继续打印 "N auto-fixed", 而磁盘上一个字节都没改。
    rejected = _write_if_changed(filepath, content, original_content, dry_run)
    if rejected:
        return rejected
    return results


def _write_if_changed(filepath: Path, content: str, original_content: str, dry_run: bool) -> list[FixResult]:
    """有变化且非 dry_run 时写回文件, 但写前必须通过语法自检 (ADR-072).

    Args:
        filepath: 文件路径
        content: 替换后内容
        original_content: 原始内容
        dry_run: 是否仅模拟

    Returns:
        被拒绝写盘时应告知调用方的结果 (正常写盘时为空列表)。

    ADR-072: 此前无任何校验直接 ``write_text``。实测
    ``py-eval-exec`` 这类 ``[^)]+`` 捕获组遇嵌套括号即截断, 把
    ``ast.literal_eval(get_cmd()`` 改成无法解析的形态, 而 CLI 仍
    打印 "1 auto-fixed" 并退出 0 —— 声称成功、磁盘已坏。

    拒绝写盘时把该规则的结果**替换**为一条如实说明的 FixResult:
    保留原 results 会让汇总继续报 "auto-fixed", 那正是要消灭的假绿灯。
    """
    if dry_run or content == original_content:
        return []

    rejected = _syntax_rejection(filepath, content)
    if rejected:
        return rejected

    try:
        filepath.write_text(content, encoding="utf-8")
    except OSError:
        return [
            FixResult(
                file=str(filepath),
                rule_id="write-failed",
                line=0,
                original="",
                fixed="[MANUAL FIX REQUIRED]",
                description="写盘失败, 文件保持原样",
            )
        ]
    return []


def _syntax_rejection(filepath: Path, content: str) -> list[FixResult]:
    """语法自检拒绝时组装如实说明的单条结果 (ADR-072, ADR-131 抽取)."""
    checked, violation, error = _verify_syntax(content, detect_language(filepath))
    if checked and violation:
        return [
            FixResult(
                file=str(filepath),
                rule_id="syntax-check-rejected",
                line=0,
                original="",
                # 必须用 MANUAL FIX REQUIRED 哨兵: _summarize 与
                # _format_text 都以该字符串判定"是否已自动修复"。若
                # 留空字符串, 汇总会把它算进 "N auto-fixed" —— 正是
                # 本 ADR 要消灭的那句假绿灯。
                fixed="[MANUAL FIX REQUIRED]",
                description=f"拒绝写盘: 修复结果无法解析 (ADR-072): {error}",
            )
        ]
    return []


def apply_fixes_to_directory(
    dirpath: Path,
    *,
    dry_run: bool = False,
    fix_ids: list[str] | None = None,
    languages: list[str] | None = None,
) -> list[FixResult]:
    """Apply auto-fixes to all code files in a directory.

    Args:
        dirpath: Directory to scan.
        dry_run: If True, report fixes without applying.
        fix_ids: Only apply these specific rule IDs. None for all.
        languages: Only fix files of these languages. None for all.

    Returns:
        List of all FixResults across all files.
    """
    extensions = {
        ".py",
        ".js",
        ".jsx",
        ".mjs",
        ".ts",
        ".tsx",
        ".rs",
        ".java",
        ".cs",
        ".cpp",
        ".go",
    }
    all_results: list[FixResult] = []

    for filepath in dirpath.rglob("*"):
        lang = _resolve_file_lang(filepath, extensions, languages)
        if lang is None:
            continue
        results = apply_fixes(filepath, language=lang, dry_run=dry_run, fix_ids=fix_ids)
        all_results.extend(results)

    return all_results
