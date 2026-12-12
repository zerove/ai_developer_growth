#!/usr/bin/env python3
"""
JCode CLI - AI-Native Development Workflow Command Line Interface

Main entry point for the JCode AI-Native SDLC ecosystem.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from typing import cast

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._common import get_project_root as get_project_root  # noqa: E402
from tools.scripts._jcode_cli_commands import (  # noqa: E402
    cmd_ai_native_workflow,
    cmd_ai_pr_review,
    cmd_ai_quality_gate,
    cmd_arch_visualizer,
    cmd_audit_attestation,
    cmd_case_quality,
    cmd_create_case_study,
    cmd_dor_check,
    cmd_init,
    cmd_metrics_telemetry,
    cmd_semantic_graph,
    cmd_validate_case_study,
)
from tools.scripts._jcode_cli_discovery import (  # noqa: E402
    cmd_explain,
    cmd_list_tools,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="jcode",
        description="JCode AI-Native SDLC Command Line Interface",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Commands:
  ai-native-workflow    Run full AI-Native workflow pipeline
  ai-quality-gate       Run AI code quality checks
  ai-pr-review          Review current git changes
  case-quality          Analyze case study quality
  validate-case         Validate case study structure
  create-case           Create new case study from template
  init                  Initialize a new JCode project (.jcode/project.yaml)
  dor-check             Check Definition of Readiness
  semantic-graph        Build/query semantic code graph
  arch-visualizer       Generate architecture visualization
  metrics-telemetry     Collect metrics telemetry
  audit-attestation     Generate audit attestation report

Examples:
  jcode ai-native-workflow --intent "Add user authentication"
  jcode ai-quality-gate --path ./src --verbose
  jcode ai-pr-review
  jcode case-quality --case case-studies/ai-task-prioritizer.md
  jcode validate-case --path case-studies/new-case.md
  jcode create-case --title "My New Case" --category "CLI Tool"
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # ai-native-workflow
    p = subparsers.add_parser("ai-native-workflow", help="Run full AI-Native workflow")
    p.add_argument("--intent", type=str, help="Feature intent description")
    p.set_defaults(func=cmd_ai_native_workflow)

    # ai-quality-gate
    p = subparsers.add_parser("ai-quality-gate", help="Run AI quality checks")
    p.add_argument("--path", type=str, help="Path to check (default: project root)")
    p.add_argument("--verbose", "-v", action="store_true", help="Show detailed issues")
    p.set_defaults(func=cmd_ai_quality_gate)

    # ai-pr-review
    p = subparsers.add_parser("ai-pr-review", help="Review current git changes")
    p.set_defaults(func=cmd_ai_pr_review)

    # case-quality
    p = subparsers.add_parser("case-quality", help="Analyze case study quality")
    p.add_argument("--case", type=str, help="Specific case study path")
    p.set_defaults(func=cmd_case_quality)

    # validate-case
    p = subparsers.add_parser("validate-case", help="Validate case study structure")
    p.add_argument("rest", nargs=argparse.REMAINDER, help="Arguments to pass through")
    p.set_defaults(func=cmd_validate_case_study)

    # create-case
    p = subparsers.add_parser("create-case", help="Create new case study")
    p.add_argument("rest", nargs=argparse.REMAINDER, help="Arguments to pass through")
    p.set_defaults(func=cmd_create_case_study)

    # init: 用 REMAINDER 接收 jcode-init 的所有参数
    # 用户调用形式: jcode init -- --lang python --name foo
    # （argparse REMAINDER 需要 -- 分隔符；这是 jcode CLI 已知模式，与 create-case 一致）
    p = subparsers.add_parser(
        "init",
        help="Initialize a new JCode project (generate .jcode/project.yaml)",
    )
    p.add_argument("rest", nargs=argparse.REMAINDER, help="Arguments forwarded to jcode-init.py (after --)")
    p.set_defaults(func=cmd_init)

    # dor-check
    p = subparsers.add_parser("dor-check", help="Check Definition of Readiness")
    p.add_argument("--intent", type=str, help="Intent to validate")
    p.set_defaults(func=cmd_dor_check)

    # semantic-graph
    p = subparsers.add_parser("semantic-graph", help="Build/query semantic graph")
    p.add_argument("--query", type=str, help="Query to execute")
    p.set_defaults(func=cmd_semantic_graph)

    # arch-visualizer
    p = subparsers.add_parser("arch-visualizer", help="Generate architecture visualization")
    p.add_argument("--output", "-o", type=str, help="Output file path")
    p.set_defaults(func=cmd_arch_visualizer)

    # metrics-telemetry
    p = subparsers.add_parser("metrics-telemetry", help="Collect metrics")
    p.set_defaults(func=cmd_metrics_telemetry)

    # audit-attestation
    p = subparsers.add_parser("audit-attestation", help="Generate audit attestation")
    p.add_argument("--intent", type=str, help="Intent for audit record")
    p.set_defaults(func=cmd_audit_attestation)

    # list-tools: 枚举所有可用入口
    p = subparsers.add_parser("list-tools", help="List all available CLI subcommands and standalone scripts")
    p.add_argument("--category", choices=["cli", "scripts", "skills", "all"], default="all")
    p.set_defaults(func=cmd_list_tools)

    # explain: 显示命令用途
    p = subparsers.add_parser("explain", help="Explain what a command does and show example usage")
    p.add_argument("command", type=str, help="Command name to explain")
    p.set_defaults(func=cmd_explain)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    try:
        func: Callable[[argparse.Namespace], int] = cast(Callable[[argparse.Namespace], int], args.func)
        return func(args)
    except KeyboardInterrupt:
        print("\n⚠️ Interrupted by user")
        return 130
    except Exception as e:  # noqa: BLE001 -- CLI 顶层分发边界：单命令失败转 exit 1 并可打印堆栈
        print(f"❌ Error: {e}")
        if args.verbose if hasattr(args, "verbose") else False:
            import traceback

            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
