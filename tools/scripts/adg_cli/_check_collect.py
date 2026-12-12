"""文件收集与过滤域真源（check.py 拆分）：目录递归收集、skip/排除过滤与 git 变更收集。

由门面 check.py 再导出全部符号。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from tools.scripts._common import walk_files
from tools.scripts.adg_cli._check_paths import _build_exclude_patterns, _is_test_file
from tools.scripts.adg_cli.core import SKIP_EXTENSIONS, is_skipped_dir
from tools.scripts.adg_cli.detect import _detect_language_from_file, detect_language
from tools.scripts.adg_cli.git import (
    _get_git_changed_files,
    _get_staged_files,
    _get_unstaged_files,
)


def _collect_files(dirpath: Path) -> list[Path]:
    """递归收集目录中所有可检查的语言文件 (模块级 helper).

    跳过 is_skipped_dir / SKIP_EXTENSIONS, 只保留 _detect_language_from_file 命中的文件.

    Args:
        dirpath: 扫描根目录

    Returns:
        文件路径列表
    """
    files_to_check: list[Path] = []
    for filepath in walk_files(dirpath, skip_dir=is_skipped_dir):
        if not filepath.is_file():
            continue
        if is_skipped_dir(filepath.name):
            continue
        if filepath.suffix in SKIP_EXTENSIONS:
            continue
        if _detect_language_from_file(filepath):
            files_to_check.append(filepath)
    return files_to_check


def _collect_directory_files(target: Path, skip_patterns: list[str]) -> list[Path]:
    """递归扫描目录 (V2.21 P5-34 拆分: 抽 _passes_skip_filters + _is_checkable_language_file).

    应用 skip_patterns + SKIP_EXTENSIONS 过滤.
    V2.17 拆分: 从 _collect_check_files (C=31) 抽出.
    """
    files: list[Path] = []
    for fp in walk_files(target, skip_dir=is_skipped_dir):
        if not fp.is_file():
            continue
        if not _passes_skip_filters(fp, target, skip_patterns):
            continue
        if _is_checkable_language_file(fp):
            files.append(fp)
    return files


def _passes_skip_filters(fp: Path, target: Path, skip_patterns: list[str]) -> bool:
    """检查文件是否通过所有 skip 过滤 (模块级 helper).

    检查 4 层过滤:
    1. is_skipped_dir (skip 目录)
    2. SKIP_EXTENSIONS (跳过扩展名)
    3. fp 自身 match skip_patterns
    4. rel path match skip_patterns

    Args:
        fp: 文件路径
        target: 扫描根目录
        skip_patterns: glob 模式列表

    Returns:
        True 表示应保留
    """
    try:
        rel_parts = fp.relative_to(target).parts
    except ValueError:
        rel_parts = fp.parts
    if any(is_skipped_dir(part) for part in rel_parts):
        return False
    if fp.suffix in SKIP_EXTENSIONS:
        return False
    if any(_match_pattern(fp, pat) for pat in skip_patterns):
        return False
    try:
        rel = fp.relative_to(target)
    except ValueError:
        rel = fp
    return not any(_match_pattern(rel, pat) for pat in skip_patterns)


def _is_checkable_language_file(fp: Path) -> bool:
    """判断文件是否在 ADG 支持的语言 (模块级 helper).

    Args:
        fp: 文件路径

    Returns:
        是否可检查的语言文件
    """
    return bool(_detect_language_from_file(fp))


def _apply_exclude_filters(files: list[Path], args: argparse.Namespace, target: Path) -> list[Path]:
    """应用 --exclude / --exclude-tests 过滤.

    V2.17 拆分: 从 _collect_check_files (C=31) 抽出.
    """
    exclude_patterns = _build_exclude_patterns(args)
    if not exclude_patterns:
        return files
    filtered: list[Path] = []
    for fp in files:
        try:
            rel = fp.relative_to(target)
        except ValueError:
            rel = fp
        if any(_match_pattern(fp, pat) or _match_pattern(rel, pat) for pat in exclude_patterns):
            continue
        if getattr(args, "exclude_tests", False) and _is_test_file(fp):
            continue
        filtered.append(fp)
    removed = len(files) - len(filtered)
    if removed:
        print(f"Excluded {removed} file(s) by pattern.", file=sys.stderr)
    return filtered


def _collect_check_files(
    target: Path, args: argparse.Namespace, project_config: dict[str, Any]
) -> tuple[list[Path], dict[str, Any]]:
    """Collect files to check and language detection info. Returns (files, detected).

    V2.17 拆分: 从 C=31 / 74 行主函数拆出 3 个 helper.
    主函数仅负责根据 mode 分发, 行数 < 40.
    """
    since = getattr(args, "since", None)
    staged = getattr(args, "staged", False)
    unstaged = getattr(args, "unstaged", False)

    if since:
        files = _get_git_changed_files(since, cwd=target.parent)
        if not files:
            print("No changed files found.", file=sys.stderr)
        detected = detect_language(target)
    elif staged:
        files = _get_staged_files(cwd=target.parent)
        if not files:
            print("No staged files found.", file=sys.stderr)
        detected = detect_language(target)
    elif unstaged:
        files = _get_unstaged_files(cwd=target.parent)
        if not files:
            print("No unstaged changes found.", file=sys.stderr)
        detected = detect_language(target)
    elif target.is_file():
        files = [target]
        detected = detect_language(target.parent)
    else:
        skip_patterns = project_config.get("skip_patterns", [])
        files = _collect_directory_files(target, skip_patterns)
        detected = detect_language(target)

    files = _apply_exclude_filters(files, args, target)
    return files, detected


def _match_pattern(filepath: Path, pattern: str) -> bool:
    """Check if filepath matches a glob pattern."""
    import fnmatch

    return fnmatch.fnmatch(str(filepath), pattern) or fnmatch.fnmatch(filepath.name, pattern)
