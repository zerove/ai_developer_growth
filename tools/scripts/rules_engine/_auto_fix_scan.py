"""Auto-fix scan helpers."""

from __future__ import annotations

from pathlib import Path

from ._auto_fix_language import detect_language


def _resolve_file_lang(
    filepath: Path,
    extensions: set[str],
    languages: list[str] | None,
) -> str | None:
    """目录扫描文件过滤 + 语言判定 (Phase 36c cc 拆分).

    Returns:
        可修复的语言名；文件应跳过时返回 None
    """
    if not filepath.is_file():
        return None
    if "__pycache__" in str(filepath) or ".git" in str(filepath) or "node_modules" in str(filepath):
        return None
    if filepath.suffix.lower() not in extensions:
        return None
    lang = detect_language(filepath)
    if not lang:
        return None
    if languages and lang not in languages:
        return None
    return lang
