"""Hooks runner: argparse 解析器构建域（P2-1 第三刀，ADR-134 拆分）。

_build_parser 与全部 _add_* 子命令注册函数。由 hooks_runner.py import 转发。

子模块（同包，逐字迁移）：_runner_parsers_basic（基础/门禁）、
_runner_parsers_exception_dep（例外/依赖图）、_runner_parsers_security（安全/供应链/工作流）。
门面保留全部 13 符号，同一函数对象。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.scripts.hooks._runner_parsers_basic import (
    _add_analysis_parsers as _add_analysis_parsers,
)
from tools.scripts.hooks._runner_parsers_basic import (
    _add_core_gate_parsers as _add_core_gate_parsers,
)
from tools.scripts.hooks._runner_parsers_basic import (
    _add_doctor_baseline_parsers as _add_doctor_baseline_parsers,
)
from tools.scripts.hooks._runner_parsers_basic import (
    _add_extended_scan_parsers as _add_extended_scan_parsers,
)
from tools.scripts.hooks._runner_parsers_exception_dep import (
    _add_dep_graph_parsers as _add_dep_graph_parsers,
)
from tools.scripts.hooks._runner_parsers_exception_dep import (
    _add_exception_action_parsers as _add_exception_action_parsers,
)
from tools.scripts.hooks._runner_parsers_exception_dep import (
    _add_exception_dep_parsers as _add_exception_dep_parsers,
)
from tools.scripts.hooks._runner_parsers_security import (
    _add_review_ledger_args as _add_review_ledger_args,
)
from tools.scripts.hooks._runner_parsers_security import (
    _add_security_parsers as _add_security_parsers,
)
from tools.scripts.hooks._runner_parsers_security import (
    _add_signature_sbom_parsers as _add_signature_sbom_parsers,
)
from tools.scripts.hooks._runner_parsers_security import (
    _add_supply_chain_subparsers as _add_supply_chain_subparsers,
)
from tools.scripts.hooks._runner_parsers_security import (
    _add_workflow_parsers as _add_workflow_parsers,
)

__all__ = [
    "_build_parser",
    "_add_doctor_baseline_parsers",
    "_add_core_gate_parsers",
    "_add_analysis_parsers",
    "_add_extended_scan_parsers",
    "_add_exception_dep_parsers",
    "_add_exception_action_parsers",
    "_add_dep_graph_parsers",
    "_add_review_ledger_args",
    "_add_supply_chain_subparsers",
    "_add_security_parsers",
    "_add_signature_sbom_parsers",
    "_add_workflow_parsers",
]


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="统一 Hook 运行器 - 多语言支持",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
支持的语言: see `hooks_runner.py full --help`

Examples:
  hooks_runner.py full --lang python,typescript
  hooks_runner.py quality-gate --path tools/scripts --full
        """,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 基础检查命令 - 支持 --lang 和 --path
    for cmd_name, help_text in [
        ("lint", "Run lint check"),
        ("format", "Run format check"),
        ("typecheck", "Run type check"),
        ("test", "Run test suite"),
        ("security", "Run security scan"),
    ]:
        sp = subparsers.add_parser(cmd_name, help=help_text)
        sp.add_argument("--lang", help="Language (auto-detect if not specified)")
        sp.add_argument("--path", type=Path, default=Path("."), help="Path to check (default: current dir)")
        sp.add_argument("--fix", action="store_true", help="Apply auto-fixes (lint/format only)")
        if cmd_name == "test":
            sp.add_argument(
                "--incremental",
                action="store_true",
                help="Only run tests affected by changed files vs --base",
            )
            sp.add_argument("--base", default="HEAD", help="Base ref for incremental test selection")

    # doctor 与 baseline 棘轮管理
    _add_doctor_baseline_parsers(subparsers)
    _add_core_gate_parsers(subparsers)
    _add_analysis_parsers(subparsers)
    _add_extended_scan_parsers(subparsers)
    _add_exception_dep_parsers(subparsers)
    _add_dep_graph_parsers(subparsers)
    _add_signature_sbom_parsers(subparsers)
    _add_security_parsers(subparsers)
    _add_workflow_parsers(subparsers)
    return parser
