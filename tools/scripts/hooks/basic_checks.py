"""基础检查函数: lint, format, typecheck, test, security.

ADR-130 门面：本模块仅再导出各 _basic_checks_* 子模块真源符号与原顶层
供应商符号（subprocess/sys/scan_secrets/ruff_command 等活属性）；子模块
内部互调一律经门面解析，字符串 patch 面（73 处）与 patch.object 保持生效。
BASIC_CHECKS 注册表在本门面以解析后的 run_* 对象构造。
"""

from __future__ import annotations

import importlib
import importlib.util
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._common import _run_git_name_only as _run_git_name_only
from tools.scripts._common import ruff_command as ruff_command
from tools.scripts.hooks._basic_checks_config import _get_test_reruns as _get_test_reruns
from tools.scripts.hooks._basic_checks_config import _get_timeout as _get_timeout
from tools.scripts.hooks._basic_checks_config import (
    _run_builtin_secret_scan as _run_builtin_secret_scan,
)
from tools.scripts.hooks._basic_checks_config import _setting as _setting
from tools.scripts.hooks._basic_checks_config import run_format_files as run_format_files
from tools.scripts.hooks._basic_checks_config import run_lint_files as run_lint_files
from tools.scripts.hooks._basic_checks_config import run_security as run_security
from tools.scripts.hooks._basic_checks_config import run_tests as run_tests
from tools.scripts.hooks._basic_checks_incremental import (
    BEHAVIOR_TESTS as BEHAVIOR_TESTS,
)
from tools.scripts.hooks._basic_checks_incremental import (
    _add_behavior_tests as _add_behavior_tests,
)
from tools.scripts.hooks._basic_checks_incremental import (
    _changed_files as _changed_files,
)
from tools.scripts.hooks._basic_checks_incremental import (
    _changed_python_files as _changed_python_files,
)
from tools.scripts.hooks._basic_checks_incremental import (
    _matches_module as _matches_module,
)
from tools.scripts.hooks._basic_checks_incremental import (
    _plugin_available as _plugin_available,
)
from tools.scripts.hooks._basic_checks_incremental import (
    _tests_for_modules as _tests_for_modules,
)
from tools.scripts.hooks._basic_checks_incremental import (
    _uncovered_changed_modules as _uncovered_changed_modules,
)
from tools.scripts.hooks._basic_checks_incremental import (
    run_tests_incremental as run_tests_incremental,
)
from tools.scripts.hooks._basic_checks_runner import (
    CODE_EXTENSIONS as CODE_EXTENSIONS,
)
from tools.scripts.hooks._basic_checks_runner import (
    INCREMENTAL_EXTENSIONS as INCREMENTAL_EXTENSIONS,
)
from tools.scripts.hooks._basic_checks_runner import _run_subprocess as _run_subprocess
from tools.scripts.hooks._basic_checks_runner import run_format_check as run_format_check
from tools.scripts.hooks._basic_checks_runner import run_lint as run_lint
from tools.scripts.hooks._basic_checks_runner import run_typecheck as run_typecheck
from tools.scripts.secret_scanner import scan_secrets as scan_secrets

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from collections.abc import Callable

    CheckResult = tuple[bool, str]

# Registry of all basic check functions for discovery
BASIC_CHECKS: dict[str, Callable[[], tuple[bool, str]]] = {
    "lint": run_lint,
    "format": run_format_check,
    "typecheck": run_typecheck,
    "test": run_tests,
    "security": run_security,
}

__all__ = [
    "BASIC_CHECKS",
    "BEHAVIOR_TESTS",
    "CODE_EXTENSIONS",
    "INCREMENTAL_EXTENSIONS",
    "Path",
    "TYPE_CHECKING",
    "_add_behavior_tests",
    "_changed_files",
    "_changed_python_files",
    "_get_test_reruns",
    "_get_timeout",
    "_matches_module",
    "_plugin_available",
    "_run_builtin_secret_scan",
    "_run_git_name_only",
    "_run_subprocess",
    "_setting",
    "_tests_for_modules",
    "_uncovered_changed_modules",
    "annotations",
    "importlib",
    "logger",
    "logging",
    "os",
    "ruff_command",
    "run_format_check",
    "run_format_files",
    "run_lint",
    "run_lint_files",
    "run_security",
    "run_tests",
    "run_tests_incremental",
    "run_typecheck",
    "scan_secrets",
    "subprocess",
    "sys",
]
