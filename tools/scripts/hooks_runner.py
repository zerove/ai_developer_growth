#!/usr/bin/env python3
"""统一 Hook 运行器（CLI 入口门面）。

业务实现按域拆至同目录子模块（P2#2，门面拆分形态）：
    - _hooks_runner_language.py : language-rules / quality-gate / governance-audit
    - _hooks_runner_doctor.py   : doctor / ci-heartbeat / pre-commit 探测
    - _hooks_runner_baseline.py : baseline validate/recompute
    - _hooks_runner_secret.py   : secret-scan
    - _hooks_runner_forwarded.py: 历史转发表（供 __getattr__ 按需解析）

本门面保留 main/build_parser 转发/_build_handlers/_dispatch 与 run_* 别名，
并显式再导出原全部顶层可达名。子模块内对可 patch 符号的调用一律经门面
解析（ADR-103/106 先例），使测试对门面属性的替换在真实路径生效。

用法见 ``python -m tools.scripts.hooks_runner --help``。
"""

from __future__ import annotations

import argparse
import importlib
import json
import logging
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._hooks_runner_baseline import (
    _baseline_file_for,
    _compare_baseline_with_current,
    _count_current_issues,
    _handle_baseline_recompute,
    _handle_baseline_validate,
)
from tools.scripts._hooks_runner_doctor import (
    _check_pre_commit_hook,
    _check_tool_available,
    _doctor_check_hooks_json,
    _doctor_check_plugins,
    _doctor_check_toolchain,
    _handle_ci_heartbeat,
    _handle_doctor,
)
from tools.scripts._hooks_runner_forwarded import (
    _CHECK_PHASES,
    _FORWARDED,
    _FORWARDED_GROUPS,
    _MULTI_COMMANDS,
    _PHASE_INDEX,
    _SIMPLE_COMMANDS,
)
from tools.scripts._hooks_runner_language import (
    _handle_governance_audit,
    _handle_language_rules,
    _handle_quality_gate,
    _language_rules_cache,
    _language_rules_fix,
    _print_check_result,
)
from tools.scripts._hooks_runner_resolver import _resolve_attr
from tools.scripts._hooks_runner_secret import (
    _handle_secret_scan,
    _output_secret_result,
    _print_secret_text,
)

# 历史 _orig_ 别名显式绑定（原经 __getattr__ 按需解析；行为一致，且使 __all__ 可达）
_orig_run_format_check = getattr(importlib.import_module("tools.scripts.hooks.basic_checks"), "run_format_check")
_orig_run_lint = getattr(importlib.import_module("tools.scripts.hooks.basic_checks"), "run_lint")
_orig_run_security = getattr(importlib.import_module("tools.scripts.hooks.basic_checks"), "run_security")
_orig_run_tests = getattr(importlib.import_module("tools.scripts.hooks.basic_checks"), "run_tests")
_orig_run_typecheck = getattr(importlib.import_module("tools.scripts.hooks.basic_checks"), "run_typecheck")
__all__ = [
    "CheckResult",
    "Language",
    "Path",
    "SecretScanResult",
    "_CHECK_PHASES",
    "_FORWARDED",
    "_FORWARDED_GROUPS",
    "_MULTI_COMMANDS",
    "_PHASE_INDEX",
    "_SIMPLE_COMMANDS",
    "_baseline_file_for",
    "_build_handlers",
    "_check_pre_commit_hook",
    "_check_tool_available",
    "_compare_baseline_with_current",
    "_count_current_issues",
    "_dispatch",
    "_doctor_check_hooks_json",
    "_doctor_check_plugins",
    "_doctor_check_toolchain",
    "_full_args",
    "_full_langs",
    "_full_path",
    "_handle_baseline_recompute",
    "_handle_baseline_validate",
    "_handle_ci_heartbeat",
    "_handle_doctor",
    "_handle_governance_audit",
    "_handle_language_rules",
    "_handle_quality_gate",
    "_handle_secret_scan",
    "_language_rules_cache",
    "_language_rules_fix",
    "_orig_run_format_check",
    "_orig_run_lint",
    "_orig_run_security",
    "_orig_run_tests",
    "_orig_run_typecheck",
    "_output_secret_result",
    "_print_check_result",
    "_print_secret_text",
    "_resolve",
    "argparse",
    "importlib",
    "json",
    "logger",
    "logging",
    "main",
    "run_format_check",
    "run_lint",
    "run_security",
    "run_tests",
    "run_typecheck",
    "scan_secrets",
    "subprocess",
    "sys",
]


def __getattr__(name: str) -> Any:
    """按需解析历史转发符号（PEP 562）。"""
    try:
        module_name, attribute = _FORWARDED[name]
    except KeyError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
    value = getattr(importlib.import_module(module_name), attribute)
    globals()[name] = value
    return value


def _resolve(name: str) -> Any:
    """经本模块解析符号，保留 monkeypatch 语义。"""
    return getattr(sys.modules[__name__], name)


from tools.scripts.language_registry import Language  # noqa: E402
from tools.scripts.rules_engine.models import CheckResult  # noqa: E402
from tools.scripts.secret_scanner import SecretScanResult, scan_secrets  # noqa: E402

logger = logging.getLogger(__name__)

_full_args: argparse.Namespace | None = None
_full_langs: list[Language] = []
_full_path: Path = Path(".")

# ─── Backward compatibility aliases for tests ───
# Tests patch these function names, so we provide aliases
# that delegate to the original implementations


def run_lint(fix: bool = False) -> tuple[bool, str]:
    """Backward compatibility alias for run_lint."""
    result: tuple[bool, str] = _resolve("_orig_run_lint")(fix)
    return result


def run_format_check(fix: bool = False) -> tuple[bool, str]:
    """Backward compatibility alias for run_format_check."""
    result: tuple[bool, str] = _resolve("_orig_run_format_check")(fix)
    return result


def run_typecheck() -> tuple[bool, str]:
    """Backward compatibility alias for run_typecheck."""
    result: tuple[bool, str] = _resolve("_orig_run_typecheck")()
    return result


def run_tests() -> tuple[bool, str]:
    """Backward compatibility alias for run_tests."""
    result: tuple[bool, str] = _resolve("_orig_run_tests")()
    return result


def run_security() -> tuple[bool, str]:
    """Backward compatibility alias for run_security."""
    result: tuple[bool, str] = _resolve("_orig_run_security")()
    return result


def _build_handlers() -> dict[str, Callable[[argparse.Namespace], int]]:
    """构建命令处理器注册表（从 _dispatch 拆出以控制函数长度）。"""
    return {
        "doctor": _resolve_attr("_handle_doctor"),
        "ci-heartbeat": _resolve_attr("_handle_ci_heartbeat"),
        "baseline": lambda a: (
            _resolve_attr("_handle_baseline_validate")(a)
            if a.baseline_action == "validate"
            else _resolve_attr("_handle_baseline_recompute")(a)
        ),
        "language-rules": _resolve_attr("_handle_language_rules"),
        "quality-gate": _resolve_attr("_handle_quality_gate"),
        "governance-audit": _resolve_attr("_handle_governance_audit"),
        "secret-scan": _resolve_attr("_handle_secret_scan"),
        "auto-fix": _resolve("_handle_auto_fix"),
        "supply-chain": _resolve("_handle_supply_chain"),
        "sbom": _resolve("_handle_sbom"),
        "verify-signature": _resolve("_handle_verify_signature"),
        "diff": lambda a: _resolve("_run_simple")(_resolve("run_diff_checks")(a.base)),
        "pre-commit": lambda a: _resolve("_run_simple")(_resolve("run_pre_commit_checks")()),
        "pr-review": lambda a: _resolve("_run_simple")(_resolve("run_pr_review")()),
        "arch-graph": lambda a: _resolve("_run_simple")(_resolve("run_arch_graph")()),
        "semantic-check": lambda a: _resolve("_run_semantic_check")(
            a.path,
            getattr(a, "lang", None),
            getattr(a, "jobs", None) or _resolve("_get_jobs_setting")(),
        ),
        "ast-fix": lambda a: _resolve("_run_ast_fix")(a.path, getattr(a, "dry_run", False)),
        "hallucination-scan": lambda a: _resolve("_run_hallucination_scan")(
            getattr(a, "path", Path(".")),
            getattr(a, "lang", None),
        ),
        "install-hooks": _resolve("_handle_install_hooks"),
        "learn": _resolve("_handle_learn"),
        "dashboard": _resolve("_handle_dashboard"),
        "db-maintain": _resolve("_handle_db_maintain"),
        "docs-validate": _resolve("_handle_docs_validate"),
        "exception": _resolve("_handle_exception"),
        "dep-graph": _resolve("_handle_dep_graph"),
        "full": lambda a: _resolve("_run_full")(a),
    }


def _dispatch(args: argparse.Namespace) -> int:
    """Dispatch the parsed command to the appropriate handler."""
    cmd = args.command

    # 增量测试: 只跑受变更影响的测试（PR 级时间预算）
    if cmd == "test" and getattr(args, "incremental", False) and not getattr(args, "lang", None):
        from tools.scripts.hooks.basic_checks import run_tests_incremental

        return _resolve("_run_simple")(lambda: run_tests_incremental(args.base))

    if cmd in _SIMPLE_COMMANDS:
        func = _resolve(_SIMPLE_COMMANDS[cmd])
        if cmd in ("lint", "format") and getattr(args, "fix", False):
            return _resolve("_run_simple")(lambda: func(fix=True))
        return _resolve("_run_simple")(func)

    # 多语言版本命令（显式指定 --lang 时使用）
    multi_commands = _MULTI_COMMANDS

    # 如果显式指定了 --lang，使用多语言版本
    if cmd in multi_commands and getattr(args, "lang", None):
        return _resolve("_run_simple")(_resolve(multi_commands[cmd])(args))

    handler = _build_handlers().get(cmd)
    if handler:
        return handler(args)

    print(f"Unknown command: {cmd}")
    return 1


def main() -> int:
    parser = _resolve("_build_parser")()
    args = parser.parse_args()
    return _dispatch(args)


if __name__ == "__main__":
    sys.exit(main())
