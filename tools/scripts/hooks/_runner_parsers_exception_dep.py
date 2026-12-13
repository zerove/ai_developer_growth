"""Hooks runner: 例外管理与依赖图参数器（ADR-134）。

由 runner_parsers 门面转发。
"""

from __future__ import annotations

import argparse
from pathlib import Path

__all__ = ["_add_exception_dep_parsers", "_add_exception_action_parsers", "_add_dep_graph_parsers"]


def _add_exception_dep_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """例外管理与依赖图命令。"""
    # 新增: Exception Manager (例外管理)
    em_parser = subparsers.add_parser("exception", help="Manage quality gate exceptions")
    em_subparsers = em_parser.add_subparsers(dest="exception_action", required=True)
    _add_exception_action_parsers(em_subparsers)


def _add_exception_action_parsers(
    em_subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    """例外管理的各子命令参数。"""
    # exception request
    em_req = em_subparsers.add_parser("request", help="Request an exception")
    em_req.add_argument("--rule-id", required=True, help="Rule ID to except")
    em_req.add_argument("--paths", required=True, help="Comma-separated paths/patterns")
    em_req.add_argument("--reason", required=True, help="Reason for exception")
    em_req.add_argument("--severity", required=True, help="Original severity (error/warning/info)")
    em_req.add_argument("--requested-severity", required=True, help="Requested severity after exception")
    em_req.add_argument("--expires", help="Expiration date (ISO format)")
    em_req.add_argument("--created-by", required=True, help="Requester")
    em_req.add_argument("--reviewers", help="Comma-separated reviewers")

    # exception approve
    em_appr = em_subparsers.add_parser("approve", help="Approve an exception request")
    em_appr.add_argument("--request-id", required=True, help="Request ID")
    em_appr.add_argument("--reviewer", required=True, help="Reviewer name")
    em_appr.add_argument("--comment", default="", help="Approval comment")

    # exception reject
    em_rej = em_subparsers.add_parser("reject", help="Reject an exception request")
    em_rej.add_argument("--request-id", required=True, help="Request ID")
    em_rej.add_argument("--reviewer", required=True, help="Reviewer name")
    em_rej.add_argument("--comment", default="", help="Rejection reason")

    # exception revoke
    em_rev = em_subparsers.add_parser("revoke", help="Revoke an approved exception")
    em_rev.add_argument("--request-id", required=True, help="Request ID")

    # exception list
    em_list = em_subparsers.add_parser("list", help="List exception requests")
    em_list.add_argument(
        "--status", choices=["pending", "approved", "rejected", "expired", "revoked"], help="Filter by status"
    )
    em_list.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    em_list.add_argument("--output", type=Path, help="Write JSON output to this file")

    # exception check-expirations
    em_subparsers.add_parser("check-expirations", help="Check for expiring exceptions")

    # exception audit
    em_subparsers.add_parser("audit", help="Generate audit report")

    # exception sync-gitops
    em_subparsers.add_parser("sync-gitops", help="Sync exceptions to/from GitOps repo")


def _add_dep_graph_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """依赖图分析命令。"""
    dg_parser = subparsers.add_parser("dep-graph", help="Analyze dependency graph")
    dg_subparsers = dg_parser.add_subparsers(dest="dep_graph_action", required=True)

    # dep-graph analyze
    dg_analyze = dg_subparsers.add_parser("analyze", help="Analyze project dependencies")
    dg_analyze.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    dg_analyze.add_argument("--sbom", type=Path, help="SBOM 文件 (JSON); 不指定时按 --path 扫描项目")
    dg_analyze.add_argument("--output", type=Path, help="Output file (JSON/Graphviz/Mermaid)")
    dg_analyze.add_argument(
        "--format", choices=["json", "graphviz", "mermaid", "tree"], default="tree", help="Output format"
    )
    dg_analyze.add_argument("--max-depth", type=int, default=-1, help="Max depth for tree format")

    # dep-graph circular
    dg_circular = dg_subparsers.add_parser("circular", help="Detect circular dependencies")
    dg_circular.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    dg_circular.add_argument("--sbom", type=Path, help="SBOM 文件 (JSON)")
    dg_circular.add_argument("--output", type=Path, help="Output file (JSON)")
    dg_circular.add_argument("--format", choices=["json"], default="json", help="Output format (仅 JSON)")

    # dep-graph conflicts
    dg_conflicts = dg_subparsers.add_parser("conflicts", help="Detect version conflicts")
    dg_conflicts.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    dg_conflicts.add_argument("--sbom", type=Path, help="SBOM 文件 (JSON)")
    dg_conflicts.add_argument("--output", type=Path, help="Output file (JSON)")
    dg_conflicts.add_argument("--format", choices=["json"], default="json", help="Output format (仅 JSON)")

    # dep-graph impact
    dg_impact = dg_subparsers.add_parser("impact", help="Analyze impact of package change")
    dg_impact.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    dg_impact.add_argument("--sbom", type=Path, help="SBOM 文件 (JSON)")
    dg_impact.add_argument("--package", required=True, help="Package name to analyze")
    dg_impact.add_argument("--version", help="Specific version (optional)")
    dg_impact.add_argument("--new-version", dest="version", help="--version 的别名 (沿用流水线里的输入名)")
    dg_impact.add_argument("--output", type=Path, help="Output file (JSON)")

    # dep-graph export
    dg_export = dg_subparsers.add_parser("export", help="Export dependency graph (mermaid/graphviz)")
    dg_export.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    dg_export.add_argument("--sbom", type=Path, help="SBOM 文件 (JSON)")
    dg_export.add_argument("--format", choices=["mermaid", "graphviz"], default="mermaid", help="Export format")
    dg_export.add_argument("--output", type=Path, help="Output file")
