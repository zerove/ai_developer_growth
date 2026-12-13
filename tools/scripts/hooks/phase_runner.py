"""Hooks runner: 检查阶段编排域（P2-1 第五刀）。

phase 调度、并行执行、full 流程与 semantic/ast-fix/hallucination 命令。
由 hooks_runner.py import 转发。

ADR-128 门面：本模块仅再导出各 _phase_runner_* 子模块的真源符号与原顶层
供应商符号，业务逻辑全部保留于真源子模块（函数体逐字迁移）；测试对门面
符号的替换经门面属性解析在真实路径生效（_resolve_phase_func 直读门面，
阶段互调经 _phase_runner_resolver）。_full_* 标量状态由状态子模块持有，
_full_langs 列表本体同一性不变。
"""

from __future__ import annotations

import argparse
import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, NamedTuple, cast

from tools.scripts.hooks._phase_runner_commands import (
    FileFixResult as FileFixResult,
)
from tools.scripts.hooks._phase_runner_commands import (
    _fix_single_file as _fix_single_file,
)
from tools.scripts.hooks._phase_runner_commands import (
    _print_directory_summary as _print_directory_summary,
)
from tools.scripts.hooks._phase_runner_commands import (
    _run_ast_fix as _run_ast_fix,
)
from tools.scripts.hooks._phase_runner_commands import (
    _run_hallucination_scan as _run_hallucination_scan,
)
from tools.scripts.hooks._phase_runner_commands import (
    _run_semantic_check as _run_semantic_check,
)
from tools.scripts.hooks._phase_runner_phases import (
    _load_phase_tables as _load_phase_tables,
)
from tools.scripts.hooks._phase_runner_phases import (
    _print_results_in_order as _print_results_in_order,
)
from tools.scripts.hooks._phase_runner_phases import (
    _resolve_alias as _resolve_alias,
)
from tools.scripts.hooks._phase_runner_phases import (
    _resolve_order as _resolve_order,
)
from tools.scripts.hooks._phase_runner_phases import (
    _resolve_phase_func as _resolve_phase_func,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_format_phase as _run_format_phase,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_full as _run_full,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_governance_audit_full as _run_governance_audit_full,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_lint_phase as _run_lint_phase,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_parallel_checks as _run_parallel_checks,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_phase as _run_phase,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_quality_gate_full as _run_quality_gate_full,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_security_phase as _run_security_phase,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_sequential_phases as _run_sequential_phases,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_test_phase as _run_test_phase,
)
from tools.scripts.hooks._phase_runner_phases import (
    _run_typecheck_phase as _run_typecheck_phase,
)
from tools.scripts.hooks._phase_runner_state import _full_args as _full_args
from tools.scripts.hooks._phase_runner_state import _full_langs as _full_langs
from tools.scripts.hooks._phase_runner_state import _full_path as _full_path
from tools.scripts.hooks.tool_runner import (
    _detect_project_languages as _detect_project_languages,
)
from tools.scripts.hooks.tool_runner import _parse_languages as _parse_languages
from tools.scripts.language_registry import Language

logger = logging.getLogger(__name__)

FileFixResult.__module__ = __name__

__all__ = [
    "Any",
    "Callable",
    "FileFixResult",
    "Language",
    "NamedTuple",
    "Path",
    "ThreadPoolExecutor",
    "_detect_project_languages",
    "_fix_single_file",
    "_full_args",
    "_full_langs",
    "_full_path",
    "_load_phase_tables",
    "_parse_languages",
    "_print_directory_summary",
    "_print_results_in_order",
    "_resolve_alias",
    "_resolve_order",
    "_resolve_phase_func",
    "_run_ast_fix",
    "_run_format_phase",
    "_run_full",
    "_run_governance_audit_full",
    "_run_hallucination_scan",
    "_run_lint_phase",
    "_run_parallel_checks",
    "_run_phase",
    "_run_quality_gate_full",
    "_run_security_phase",
    "_run_semantic_check",
    "_run_sequential_phases",
    "_run_test_phase",
    "_run_typecheck_phase",
    "argparse",
    "as_completed",
    "cast",
    "logger",
    "logging",
    "time",
]
