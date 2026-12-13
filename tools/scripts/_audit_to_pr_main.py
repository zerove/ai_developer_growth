"""audit_to_pr CLI 域真源（ADR-138）：stdin/审计流程分发与 main。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from tools.scripts._audit_to_pr_cli import _build_audit_to_pr_parser as _build_audit_to_pr_parser
from tools.scripts._audit_to_pr_core import format_audit_results_json as format_audit_results_json
from tools.scripts._audit_to_pr_core import format_pr_report as format_pr_report
from tools.scripts._audit_to_pr_core import parse_audit_output as parse_audit_output
from tools.scripts._audit_to_pr_core import run_governance_audit as run_governance_audit
from tools.scripts._audit_to_pr_pr import create_github_pr as create_github_pr
from tools.scripts._audit_to_pr_resolver import _resolve_attr


def _handle_stdin_mode() -> int:
    """处理 stdin 模式（兼容旧版本）。"""
    input_data = sys.stdin.read()
    if not input_data:
        print("❌ Error: No input provided to audit-to-pr.")
        return 1
    print(_resolve_attr("format_audit_results_json")(input_data))
    return 0


def _run_audit_and_generate_report(full: bool) -> tuple[dict[str, Any], str]:
    """运行审计并生成报告。"""
    print("🔍 运行治理审计...", file=sys.stderr)
    audit_result = _resolve_attr("run_governance_audit")(full=full)
    parsed = _resolve_attr("parse_audit_output")(audit_result.get("stdout", ""))
    report = _resolve_attr("format_pr_report")(audit_result, parsed)
    return audit_result, report


def _handle_output(report: str, output: Path | None) -> None:
    """处理输出到文件。"""
    if output:
        output.write_text(report, encoding="utf-8")
        print(f"📝 报告已写入: {output}", file=sys.stderr)


def _handle_create_pr(report: str, title: str, base: str) -> int:
    """处理创建 PR。"""
    print("📤 创建 GitHub PR...", file=sys.stderr)
    pr_result = _resolve_attr("create_github_pr")(title, report, base)
    if pr_result["success"]:
        print(f"✅ PR 创建成功: {pr_result['pr_url']}", file=sys.stderr)
        return 0
    else:
        print(f"❌ PR 创建失败: {pr_result['error']}", file=sys.stderr)
        return 1


def _handle_stdout_output(report: str, output: Path | None, create_pr: bool) -> None:
    """处理标准输出。"""
    if not output and not create_pr:
        print(report)


def _run_audit_workflow(args: argparse.Namespace) -> int:
    """执行审计主流程: 跑审计 + 输出 + (可选) 创建 PR.

    V2.19 P3-47 拆分: 从 main (B=6) 抽出.
    返回 exit code.
    """
    audit_result, report = _resolve_attr("_run_audit_and_generate_report")(full=not args.no_full)

    # 输出到文件
    _resolve_attr("_handle_output")(report, args.output)

    # 创建 PR
    if args.create_pr:
        return _resolve_attr("_handle_create_pr")(report, args.title, args.base)

    # 如果没有指定输出文件，打印到 stdout
    _resolve_attr("_handle_stdout_output")(report, args.output, args.create_pr)

    return 0 if audit_result["success"] else 1


def main() -> int:
    """CLI 入口 (orchestrator).

    V2.19 P3-47 拆分: 从 B=6 main 拆出 _run_audit_workflow.
    主函数仅负责: 解析参数 → 委托 stdin / 审计流程 / help 路径.
    """
    parser = _resolve_attr("_build_audit_to_pr_parser")()
    args = parser.parse_args()

    # 兼容旧版本：从 stdin 读取 JSON
    if args.stdin:
        return _resolve_attr("_handle_stdin_mode")()

    # 运行审计
    if args.run_audit or args.create_pr:
        return _resolve_attr("_run_audit_workflow")(args)

    # 无参数时显示帮助
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
