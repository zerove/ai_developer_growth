"""ADG CLI 单文件/目录检查门面（check.py 拆分后）。

真源按域迁至同目录子模块：``_check_per_file``（逐文件检查）、``_check_line_scan``
（逐行与 Rust 扫描）、``_check_parallel``（并行与目录入口）、``_check_collect``
（文件收集与过滤）。本门面显式再导出原全部顶层可达名（含原导入名），保住
``from tools.scripts.adg_cli.check import ...`` 与门面属性替换面（ADR-103）。
"""

from __future__ import annotations

import argparse as argparse
import re as re
import sys as sys
from pathlib import Path as Path
from typing import Any as Any

from tools.scripts._common import walk_files as walk_files
from tools.scripts.adg_cli._cache import FileCheckCache as FileCheckCache
from tools.scripts.adg_cli._cache import init_worker_cache as init_worker_cache
from tools.scripts.adg_cli._cache import worker_cache as worker_cache
from tools.scripts.adg_cli._check_collect import (
    _apply_exclude_filters as _apply_exclude_filters,
)
from tools.scripts.adg_cli._check_collect import (
    _collect_check_files as _collect_check_files,
)
from tools.scripts.adg_cli._check_collect import (
    _collect_directory_files as _collect_directory_files,
)
from tools.scripts.adg_cli._check_collect import (
    _collect_files as _collect_files,
)
from tools.scripts.adg_cli._check_collect import (
    _is_checkable_language_file as _is_checkable_language_file,
)
from tools.scripts.adg_cli._check_collect import (
    _match_pattern as _match_pattern,
)
from tools.scripts.adg_cli._check_collect import (
    _passes_skip_filters as _passes_skip_filters,
)
from tools.scripts.adg_cli._check_line_scan import (
    _enclosing_rust_fn_returns_option as _enclosing_rust_fn_returns_option,
)
from tools.scripts.adg_cli._check_line_scan import (
    _has_rust_doc_comment_before as _has_rust_doc_comment_before,
)
from tools.scripts.adg_cli._check_line_scan import (
    _question_mark_has_error_context as _question_mark_has_error_context,
)
from tools.scripts.adg_cli._check_line_scan import (
    _scan_line_by_line as _scan_line_by_line,
)
from tools.scripts.adg_cli._check_parallel import (
    _check_file_cached_worker as _check_file_cached_worker,
)
from tools.scripts.adg_cli._check_parallel import (
    _check_files_parallel as _check_files_parallel,
)
from tools.scripts.adg_cli._check_parallel import (
    _make_check_error_issue as _make_check_error_issue,
)
from tools.scripts.adg_cli._check_parallel import (
    _run_checks as _run_checks,
)
from tools.scripts.adg_cli._check_parallel import (
    check_directory as check_directory,
)
from tools.scripts.adg_cli._check_paths import _build_exclude_patterns as _build_exclude_patterns
from tools.scripts.adg_cli._check_paths import _is_test_file as _is_test_file
from tools.scripts.adg_cli._check_per_file import (
    _check_anti_patterns as _check_anti_patterns,
)
from tools.scripts.adg_cli._check_per_file import (
    _check_ast_semantic as _check_ast_semantic,
)
from tools.scripts.adg_cli._check_per_file import (
    _check_pattern as _check_pattern,
)
from tools.scripts.adg_cli._check_per_file import (
    _check_python_complexity as _check_python_complexity,
)
from tools.scripts.adg_cli._check_per_file import (
    _is_pattern_excluded as _is_pattern_excluded,
)
from tools.scripts.adg_cli._check_per_file import (
    _scan_multiline as _scan_multiline,
)
from tools.scripts.adg_cli._check_per_file import (
    check_file as check_file,
)
from tools.scripts.adg_cli.core import SKIP_EXTENSIONS as SKIP_EXTENSIONS
from tools.scripts.adg_cli.core import Issue as Issue
from tools.scripts.adg_cli.core import _make_issue as _make_issue
from tools.scripts.adg_cli.core import _severity_rank as _severity_rank
from tools.scripts.adg_cli.core import is_skipped_dir as is_skipped_dir
from tools.scripts.adg_cli.detect import _detect_language_from_file as _detect_language_from_file
from tools.scripts.adg_cli.detect import detect_language as detect_language
from tools.scripts.adg_cli.git import _get_git_changed_files as _get_git_changed_files
from tools.scripts.adg_cli.git import _get_staged_files as _get_staged_files
from tools.scripts.adg_cli.git import _get_unstaged_files as _get_unstaged_files
from tools.scripts.app_config import get_setting as get_setting
from tools.scripts.rules_engine.regex_cache import guard_pattern as guard_pattern

__all__ = [
    "argparse",
    "re",
    "sys",
    "Path",
    "Any",
    "walk_files",
    "FileCheckCache",
    "init_worker_cache",
    "worker_cache",
    "_build_exclude_patterns",
    "_is_test_file",
    "SKIP_EXTENSIONS",
    "Issue",
    "_make_issue",
    "_severity_rank",
    "is_skipped_dir",
    "_detect_language_from_file",
    "detect_language",
    "_get_git_changed_files",
    "_get_staged_files",
    "_get_unstaged_files",
    "get_setting",
    "guard_pattern",
    "_check_ast_semantic",
    "_check_python_complexity",
    "check_file",
    "_check_anti_patterns",
    "_check_pattern",
    "_is_pattern_excluded",
    "_scan_multiline",
    "_question_mark_has_error_context",
    "_enclosing_rust_fn_returns_option",
    "_has_rust_doc_comment_before",
    "_scan_line_by_line",
    "check_directory",
    "_collect_files",
    "_run_checks",
    "_make_check_error_issue",
    "_check_file_cached_worker",
    "_check_files_parallel",
    "_collect_directory_files",
    "_passes_skip_filters",
    "_is_checkable_language_file",
    "_apply_exclude_filters",
    "_collect_check_files",
    "_match_pattern",
]
