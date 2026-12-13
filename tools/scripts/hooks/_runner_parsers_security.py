"""Hooks runner: 安全供应链与工作流参数器（ADR-134）。

由 runner_parsers 门面转发。
"""

from __future__ import annotations

import argparse
from pathlib import Path

__all__ = [
    "_add_review_ledger_args",
    "_add_supply_chain_subparsers",
    "_add_security_parsers",
    "_add_signature_sbom_parsers",
    "_add_workflow_parsers",
]


def _add_review_ledger_args(parser: argparse.ArgumentParser) -> None:
    """为 supply-chain 子命令添加复核台账参数。"""
    parser.add_argument("--review-ledger", type=Path, help="Write license review ledger JSON for periodic tracking")
    parser.add_argument(
        "--review-ledger-baseline",
        type=Path,
        help="Compare current license review ledger against a baseline ledger JSON",
    )
    parser.add_argument(
        "--fail-on-review-new",
        action="store_true",
        help="Fail when baseline diff reports newly added license review items (requires --review-ledger-baseline)",
    )
    parser.add_argument(
        "--review-allowlist",
        type=Path,
        help="Path to accepted license review allowlist (JSON/YAML) to exclude known items from review/ratchet",
    )
    parser.add_argument(
        "--review-dispositions",
        type=Path,
        help="Path to license review disposition/status records (JSON/YAML) merged into ledger/checklist",
    )
    parser.add_argument(
        "--review-checklist",
        type=Path,
        help="Write periodic license review checklist (Markdown) with status/disposition summary",
    )


def _add_supply_chain_subparsers(sc_subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """注册 supply-chain 子命令 (scan/sbom/compliance/freshness/verify)。"""
    sc_scan = sc_subparsers.add_parser("scan", help="Scan supply chain for vulnerabilities")
    sc_scan.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    sc_scan.add_argument("--format", choices=["text", "json", "sarif"], default="text", help="Output format")
    sc_scan.add_argument("--output", type=Path, help="Output file path")
    sc_scan.add_argument(
        "--fail-on", choices=["critical", "high", "medium", "low"], default="high", help="Fail on severity level"
    )
    sc_scan.add_argument("--policy-file", type=Path, help="Path to license policy file (applies license rules)")
    _add_review_ledger_args(sc_scan)

    sc_sbom = sc_subparsers.add_parser("sbom", help="Generate SBOM (Software Bill of Materials)")
    sc_sbom.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    sc_sbom.add_argument("--output", type=Path, help="Output file path (default: stdout)")
    sc_sbom.add_argument("--format", choices=["json", "spdx", "cyclonedx"], default="json", help="Output format")

    sc_compliance = sc_subparsers.add_parser("compliance", help="Check supply chain compliance against policy")
    sc_compliance.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    sc_compliance.add_argument("--policy-file", type=Path, help="Path to policy file")
    sc_compliance.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    sc_compliance.add_argument("--output", type=Path, help="Output file path")
    _add_review_ledger_args(sc_compliance)

    sc_freshness = sc_subparsers.add_parser("freshness", help="Check dependency freshness")
    sc_freshness.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    sc_freshness.add_argument("--max-age-days", type=int, default=90, help="Maximum age in days")
    sc_freshness.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    sc_freshness.add_argument("--output", type=Path, help="Output file path")

    sc_verify = sc_subparsers.add_parser("verify", help="Verify supply chain integrity (SLSA provenance)")
    sc_verify.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    sc_verify.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    sc_verify.add_argument("--output", type=Path, help="Output file path")


def _add_security_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """安全类命令: semantic-check/ast-fix/hallucination-scan/secret-scan/auto-fix/supply-chain/sbom/verify-signature"""
    sc_parser = subparsers.add_parser("supply-chain", help="Multi-language supply chain security")
    sc_subparsers = sc_parser.add_subparsers(dest="sc_action", required=True)
    _add_supply_chain_subparsers(sc_subparsers)


def _add_signature_sbom_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """SBOM 兼容与签名验证命令。"""
    # Keep backward compatible sbom parser at top level
    sbom_parser = subparsers.add_parser("sbom", help="Generate SBOM (Software Bill of Materials)")
    sbom_parser.add_argument("--path", type=Path, default=Path("."), help="Project root path")
    sbom_parser.add_argument("--output", type=Path, help="Output file path (default: stdout)")
    sbom_parser.add_argument("--format", choices=["json", "spdx"], default="json", help="Output format")

    # 新增: 签名验证
    vs_parser = subparsers.add_parser("verify-signature", help="Verify package/container signatures")
    vs_parser.add_argument("--cosign", help="Container image to verify with cosign")
    vs_parser.add_argument("--cosign-key", help="Cosign public key path")
    vs_parser.add_argument("--slsa", type=Path, help="Path to package for SLSA provenance verification")
    vs_parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")


def _add_workflow_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """工作流辅助命令: exception/dep-graph/pre-commit/pr-review/arch-graph/install-hooks/learn/dashboard/full"""
    subparsers.add_parser("pre-commit", help="Pre-commit hook: check staged files only")
    subparsers.add_parser("pr-review", help="Run automated AI PR review")
    subparsers.add_parser("arch-graph", help="Generate architecture dependency graph (Mermaid)")

    install_parser = subparsers.add_parser("install-hooks", help="Install git hooks")
    install_parser.add_argument("--pre-push", action="store_true", help="Install pre-push hook")
    install_parser.add_argument("--pre-commit", action="store_true", help="Install pre-commit hook")

    learn_parser = subparsers.add_parser("learn", help="AI-driven rule generation from codebase analysis")
    learn_parser.add_argument(
        "project_path", type=Path, nargs="?", default=Path("."), help="Project root (default: current dir)"
    )
    learn_parser.add_argument("--output", "-o", type=Path, help="Output rules YAML file")
    learn_parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")

    dashboard_parser = subparsers.add_parser("dashboard", help="Start quality dashboard web server")
    dashboard_parser.add_argument("--port", type=int, default=8765, help="Port (default: 8765)")
    dashboard_parser.add_argument("--db", help="SQLite database path (default: [tool.adg].trend_db)")

    db_maintain_parser = subparsers.add_parser("db-maintain", help="统一存储维护：裁剪运行历史（保留窗口）并回收空间")
    db_maintain_parser.add_argument("--retention-days", type=int, default=90, help="运行历史保留天数 (default: 90)")
    db_maintain_parser.add_argument("--db", help="SQLite database path (default: [tool.adg].trend_db)")

    full_parser = subparsers.add_parser(
        "full",
        help="Run all checks (lint, format, typecheck, test, security, quality-gate, governance-audit)",
    )
    full_parser.add_argument("--lang", help="Comma-separated languages (auto-detect if not specified)")
    full_parser.add_argument("--path", type=Path, default=Path("."), help="Project root path")
