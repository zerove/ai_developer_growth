"""校验执行域（自 cli.py 拆分，函数体逐字搬移）。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from tools.scripts._common import file_hash_full as _file_hash
from tools.scripts._common import load_cache as _load_cache
from tools.scripts._common import save_cache as _save_cache

from .models import ValidationResult
from .pipeline import detect_language_from_file, validate_directory, validate_file


def _get_supported_files(dirpath: Path, exclude: list[str]) -> list[Path]:
    """Get all supported files in a directory."""
    exclude = exclude or [
        "node_modules",
        "target",
        "vendor",
        ".git",
        "__pycache__",
        ".venv",
    ]
    files = []
    for fp in sorted(dirpath.rglob("*")):
        if not fp.is_file():
            continue
        if any(ex in fp.parts for ex in exclude):
            continue
        if detect_language_from_file(fp):
            files.append(fp)
    return files


def _validate_changed_files(
    changed_files: list[Path],
    language: str | None,
    custom_rules: dict[str, Any] | None,
) -> list[ValidationResult]:
    """校验 --changed-files 给出的文件列表.

    V2.17 P2-5 拆分: 从 _collect_results (D=21) 抽出.
    不存在文件跳过; 语言未指定则自动 detect.
    """
    results: list[ValidationResult] = []
    for fp in changed_files:
        if not fp.exists():
            continue
        lang = language or detect_language_from_file(fp)
        if lang:
            results.append(validate_file(fp, lang, custom_rules=custom_rules))
    return results


def _validate_single_file(
    path: Path,
    language: str | None,
    custom_rules: dict[str, Any] | None,
    incremental: bool,
) -> list[ValidationResult] | None:
    """校验单个文件, 支持 incremental cache.

    V2.17 P2-5 拆分: 从 _collect_results (D=21) 抽出.
    返回 None = 语言无法检测 (错误);
    返回 [] = 文件未变 (incremental 命中);
    返回 [result] = 正常校验结果.
    """
    if language is None:
        language = detect_language_from_file(path)
    if language is None:
        print(
            f"Error: Cannot detect language for {path}. Use --lang.",
            file=sys.stderr,
        )
        return None

    if incremental:
        fh = _file_hash(path)
        cache_file = path.parent / ".rule-cache"
        cache = _load_cache(cache_file)
        if cache.get(str(path)) == fh:
            return []  # File unchanged
        cache[str(path)] = fh
        _save_cache(cache_file, cache)

    return [validate_file(path, language, custom_rules=custom_rules)]


def _validate_directory(
    path: Path,
    language: str | None,
    custom_rules: dict[str, Any] | None,
    auto_detect: bool,
    exclude: list[str],
    incremental: bool,
) -> list[ValidationResult] | None:
    """校验目录, 支持 incremental cache 与 auto-detect (V2.21 P5-60 拆分: 抽 _validate_incremental + _validate_full)."""
    if language is None and not auto_detect:
        print("Error: Use --lang or --auto-detect for directories.", file=sys.stderr)
        return None

    if incremental:
        return _validate_incremental(path, language, custom_rules, exclude)
    return _validate_full(path, language, custom_rules, exclude)


def _validate_incremental(
    path: Path,
    language: str | None,
    custom_rules: dict[str, Any] | None,
    exclude: list[str],
) -> list[ValidationResult]:
    """Incremental 模式校验: cache + 只查变化文件 (模块级 helper).

    Args:
        path: 目录路径
        language: 显式语言 (None = 自动检测)
        custom_rules: 自定义规则
        exclude: 排除模式列表

    Returns:
        ValidationResult 列表
    """
    cache_file = path / ".rule-cache"
    cache = _load_cache(cache_file)
    all_files = _get_supported_files(path, exclude)
    changed = [f for f in all_files if _file_hash(f) != cache.get(str(f))]
    for f in all_files:
        cache[str(f)] = _file_hash(f)
    _save_cache(cache_file, cache)
    results: list[ValidationResult] = []
    for fp in changed:
        lang = language or detect_language_from_file(fp)
        if lang:
            results.append(validate_file(fp, lang, custom_rules=custom_rules))
    if not results:
        print("No changed files detected (incremental mode).")
    return results


def _validate_full(
    path: Path,
    language: str | None,
    custom_rules: dict[str, Any] | None,
    exclude: list[str],
) -> list[ValidationResult]:
    """全量模式校验: validate_directory (模块级 helper).

    Args:
        path: 目录路径
        language: 显式语言
        custom_rules: 自定义规则
        exclude: 排除模式列表

    Returns:
        ValidationResult 列表
    """
    return validate_directory(path, language, exclude, custom_rules=custom_rules)


def _collect_results(
    args: argparse.Namespace,
    language: str | None,
    custom_rules: dict[str, Any] | None,
) -> list[ValidationResult] | None:
    """Collect validation results based on CLI arguments (orchestrator).

    V2.17 P2-5 拆分: 从 D=21 / 80 行主函数拆出 3 个 collector.
    主函数仅按 args 类型分发:
    - changed_files → _validate_changed_files
    - 单文件      → _validate_single_file
    - 目录        → _validate_directory
    """
    if args.changed_files:
        return _validate_changed_files(args.changed_files, language, custom_rules)
    if args.path.is_file():
        return _validate_single_file(args.path, language, custom_rules, args.incremental)
    return _validate_directory(
        args.path,
        language,
        custom_rules,
        args.auto_detect,
        args.exclude,
        args.incremental,
    )
