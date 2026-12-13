"""Main rules engine orchestrator - coordinates all checkers.

门面（ADR-141）：目录编排逐字拆至 _checker_directory，运行原语逐字拆至
_checker_runner；本模块保留原有全部再导出导入行与 check_file 再导出面，
跨域调用（_check_with_cache 等）经本门面活属性解析保 patch 替身面。
"""

from __future__ import annotations

import contextlib  # noqa: F401
from pathlib import Path  # noqa: F401
from typing import TYPE_CHECKING, Any  # noqa: F401

from tools.scripts.app_config import get_setting  # noqa: F401
from tools.scripts.rules_engine.logger import logger  # noqa: F401

from ._checker_arch import _run_architecture_analysis as _run_architecture_analysis
from ._checker_cache import _cache_hit_rate as _cache_hit_rate
from ._checker_cache import _init_cache_store as _init_cache_store
from ._checker_cache import _result_payload as _result_payload
from ._checker_directory import check_directory as check_directory
from ._checker_file import _apply_context_role as _apply_context_role
from ._checker_file import _check_file_skip_conditions as _check_file_skip_conditions
from ._checker_file import _degraded_issue as _degraded_issue
from ._checker_file import _file_not_found_result as _file_not_found_result
from ._checker_file import _prepare_file_check as _prepare_file_check
from ._checker_file import _run_all_checkers as _run_all_checkers
from ._checker_file import _run_semantic_checks as _run_semantic_checks
from ._checker_file import _undecodable_file_issue as _undecodable_file_issue
from ._checker_file import check_file as check_file
from ._checker_linters import _batched_linters as _batched_linters
from ._checker_linters import _map_severity as _map_severity
from ._checker_linters import _parse_linter_output as _parse_linter_output
from ._checker_markers import DEFAULT_EXCLUDED_DIRS as DEFAULT_EXCLUDED_DIRS
from ._checker_markers import FRAMEWORK_DETECTORS as FRAMEWORK_DETECTORS
from ._checker_markers import _check_marker as _check_marker
from ._checker_markers import _check_package_json as _check_package_json
from ._checker_markers import _check_text_contains as _check_text_contains
from ._checker_markers import _config_excluded_dirs as _config_excluded_dirs
from ._checker_markers import _detect_framework as _detect_framework
from ._checker_markers import _detect_language as _detect_language
from ._checker_markers import _discover_target_files as _discover_target_files
from ._checker_noqa import _filter_suppressed_issues as _filter_suppressed_issues
from ._checker_noqa import _is_issue_suppressed as _is_issue_suppressed
from ._checker_noqa import _load_ignored_rules as _load_ignored_rules
from ._checker_noqa import _parse_noqa_lines as _parse_noqa_lines
from ._checker_rules import _load_directory_rules as _load_directory_rules
from ._checker_runner import _check_files_parallel as _check_files_parallel
from ._checker_runner import _check_files_serial as _check_files_serial
from ._checker_runner import _check_with_cache as _check_with_cache
from .models import CheckResult, Issue  # noqa: F401
from .rule_loader import load_rules_for_language

if TYPE_CHECKING:
    from .store import CheckStore  # noqa: F401

__all__ = [
    "DEFAULT_EXCLUDED_DIRS",
    "FRAMEWORK_DETECTORS",
    "check_directory",
    "check_file",
    "load_rules_for_language",
]

# ── 缓存可观测性词汇表（cache/stats 对齐第一阶段）────────────
CACHE_ENGINE_ID = "rules_engine_check_store"
CACHE_REASON_DISABLED = "cache_disabled"
