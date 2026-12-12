"""CLI 入口门面（自 cli.py 拆分，P2#2 第二波）。

业务实现按域拆至同目录子模块：
    - _cli_parser.py   : build_parser（模板数据型长函数整函数保全，ADR-103 口径）
    - _cli_validate.py : _get_supported_files 与各 _validate_* / _collect_results
    - _cli_fix.py      : _apply_auto_fix / _check_thresholds
    - _cli_entry.py    : print_results / _load_custom_rules / _handle_* / main

本门面显式再导出原全部顶层可达名（19 个函数定义 + 导入名）。
原文件对 pipeline 的引用形态为 from-import 绑定（detect_language_from_file /
validate_directory / validate_file），搬移时原样保全于 _cli_validate 子模块，
未改引用方式；无 cli.* 型 patch 面（复核结论见拆分报告）。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from tools.scripts._common import file_hash_full as _file_hash
from tools.scripts._common import load_cache as _load_cache
from tools.scripts._common import save_cache as _save_cache

from ._cli_entry import (
    _emit_non_text_output,
    _handle_auto_fix,
    _handle_health_score,
    _handle_linters,
    _handle_output,
    _handle_text_output,
    _load_custom_rules,
    main,
    print_results,
)
from ._cli_fix import _apply_auto_fix, _check_thresholds
from ._cli_output import _print_json_results, _print_text_results
from ._cli_parser import build_parser
from ._cli_validate import (
    _collect_results,
    _get_supported_files,
    _validate_changed_files,
    _validate_directory,
    _validate_full,
    _validate_incremental,
    _validate_single_file,
)
from .health import calculate_health_score
from .models import FixResult, ValidationResult
from .pipeline import detect_language_from_file, validate_directory, validate_file

__all__ = [
    "Any",
    "FixResult",
    "Path",
    "ValidationResult",
    "_apply_auto_fix",
    "_check_thresholds",
    "_collect_results",
    "_emit_non_text_output",
    "_file_hash",
    "_get_supported_files",
    "_handle_auto_fix",
    "_handle_health_score",
    "_handle_linters",
    "_handle_output",
    "_handle_text_output",
    "_load_cache",
    "_load_custom_rules",
    "_print_json_results",
    "_print_text_results",
    "_save_cache",
    "_validate_changed_files",
    "_validate_directory",
    "_validate_full",
    "_validate_incremental",
    "_validate_single_file",
    "argparse",
    "build_parser",
    "calculate_health_score",
    "detect_language_from_file",
    "main",
    "print_results",
    "sys",
    "validate_directory",
    "validate_file",
]
