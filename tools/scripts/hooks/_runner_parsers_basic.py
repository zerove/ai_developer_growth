"""Hooks runner: 基础与核心门禁参数器（ADR-134）。

由 runner_parsers 门面转发。
"""

from __future__ import annotations

import argparse
from pathlib import Path

__all__ = [
    "_add_doctor_baseline_parsers",
    "_add_extended_scan_parsers",
    "_add_core_gate_parsers",
    "_add_analysis_parsers",
]


def _add_doctor_baseline_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """doctor 与 baseline 棘轮管理命令。"""
    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Diagnose hook/gate environment health (pre-commit, tools, baseline)",
    )
    doctor_parser.add_argument("--path", type=Path, default=Path("."), help="Project root")

    # CI 存活心跳（ADR-057）：检测门禁自身是否还活着，必须在 CI 之外运行
    heartbeat_parser = subparsers.add_parser(
        "ci-heartbeat",
        help="Check whether remote CI actually ran jobs (must run outside CI, see ADR-057)",
    )
    heartbeat_parser.add_argument("--repo", default="", help="owner/name (default: from env or git remote)")
    heartbeat_parser.add_argument("--workflow", default="ci.yml", help="Workflow file to probe")
    heartbeat_parser.add_argument("--stale-hours", type=int, default=24, help="Stale threshold in hours")
    heartbeat_parser.add_argument("--json", action="store_true", help="JSON output")
    heartbeat_parser.add_argument(
        "--alert",
        action="store_true",
        help="On failure open/update a deduplicated Issue; close it on recovery",
    )

    # 质量基线管理
    baseline_parser = subparsers.add_parser("baseline", help="Quality ratchet baseline management")
    baseline_sub = baseline_parser.add_subparsers(dest="baseline_action", required=True)
    bl_validate = baseline_sub.add_parser("validate", help="Validate baseline file structure")
    bl_validate.add_argument(
        "--file", type=Path, default=None, help="Baseline path (default: <root>/.jcode/baseline.json)"
    )
    bl_recompute = baseline_sub.add_parser(
        "recompute",
        help="Recompute current issues and compare with baseline (CI anti-tamper check)",
    )
    bl_recompute.add_argument("--path", type=Path, default=Path("."), help="Project root")
    bl_recompute.add_argument(
        "--file", type=Path, default=None, help="Baseline path (default: <root>/.jcode/baseline.json)"
    )


def _add_extended_scan_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """扩展扫描命令: secret-scan/auto-fix（ADR-091 起 quality-gate-new 已退役）。"""
    # 新增: Secret Scan
    ss_parser = subparsers.add_parser("secret-scan", help="Scan for secrets in code (gitleaks, trufflehog)")
    ss_parser.add_argument("--path", type=Path, default=Path("."), help="Path to scan")
    ss_parser.add_argument("--workspace", action="store_true", default=True, help="Scan workspace")
    ss_parser.add_argument("--no-workspace", action="store_false", dest="workspace", help="Skip workspace scan")
    ss_parser.add_argument("--history", action="store_true", default=True, help="Scan git history")
    ss_parser.add_argument("--no-history", action="store_false", dest="history", help="Skip git history scan")
    ss_parser.add_argument("--pr-diff", action="store_true", help="Scan PR diff only")
    ss_parser.add_argument("--tools", help="Comma-separated tools: gitleaks,trufflehog,detect-secrets")
    ss_parser.add_argument("--format", choices=["text", "json", "sarif"], default="text", help="Output format")
    ss_parser.add_argument("--output", type=Path, help="Output file path")

    # ADR-091: quality-gate-new 子命令已退役 (v2.25)。门禁编排唯一入口为
    # quality-gate; 旧调用请改用: hooks_runner quality-gate --path <路径> [--full]。
    # QualityGateEngine/run_quality_gate 仍保留为库调用, 见 tools/scripts/quality_gate.py。

    # 新增: Auto-fix
    af_parser = subparsers.add_parser("auto-fix", help="Run auto-fix on code issues")
    af_parser.add_argument("--path", type=Path, default=Path("."), help="Path to fix")
    af_parser.add_argument(
        "--strategy", choices=["auto", "interactive", "dry_run", "batch_pr"], default="auto", help="Fix strategy"
    )
    af_parser.add_argument(
        "--safety", choices=["safe", "low_risk", "medium_risk", "high_risk"], default="safe", help="Max safety level"
    )
    af_parser.add_argument("--max-per-file", type=int, default=50, help="Max fixes per file")
    af_parser.add_argument("--no-backup", action="store_true", help="Don't create backups")
    af_parser.add_argument("--run-tests", action="store_true", help="Run regression tests after fix")
    af_parser.add_argument("--test-cmd", help="Test command to run")
    af_parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    af_parser.add_argument("--output", type=Path, help="Output file path")


def _add_core_gate_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """核心门禁命令: language-rules/quality-gate/governance-audit/docs-validate/diff 等"""
    lr_parser = subparsers.add_parser("language-rules", help="Run language-specific rules validation")
    lr_parser.add_argument("--path", type=Path, default=Path("."), help="Path to validate")
    lr_parser.add_argument("--lang", help="Language (auto-detect if not specified)")
    lr_parser.add_argument("--jobs", "-j", type=int, help="Parallel workers (default: from [tool.adg].jobs)")
    lr_parser.add_argument("--fix", action="store_true", help="Apply auto-fixes to fixable issues")
    lr_parser.add_argument("--cache", action="store_true", help="启用增量缓存（复用检查历史）")
    lr_parser.add_argument("--db", help="统一存储数据库路径（默认 [tool.adg].trend_db)")
    lr_parser.add_argument("--format", choices=["text", "json"], default="text", help="输出格式")

    qg_parser = subparsers.add_parser("quality-gate", help="Run AI Quality Gate checks")
    qg_parser.add_argument("--path", type=Path, default=Path("tools/scripts"), help="Path to check")
    qg_parser.add_argument("--full", action="store_true", help="Run all checks")
    qg_parser.add_argument("--check-annotation", action="store_true", help="Check AI annotation")
    qg_parser.add_argument("--check-security", action="store_true", help="Check security patterns")
    qg_parser.add_argument("--check-type", action="store_true", help="Check type safety")
    qg_parser.add_argument("--check-error", action="store_true", help="Check error handling")
    qg_parser.add_argument("--check-structure", action="store_true", help="Check code structure")
    qg_parser.add_argument("--check-patterns", action="store_true", help="Check all anti-patterns")
    qg_parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")

    ga_parser = subparsers.add_parser("governance-audit", help="Run Governance Auditor checks")
    ga_parser.add_argument("--full", action="store_true", help="Run all governance checks")
    ga_parser.add_argument("--validate-docs", action="store_true", help="Validate governance docs")
    ga_parser.add_argument("--check-ai-sdlc", action="store_true", help="Check AI-SDLC compliance")
    ga_parser.add_argument("--audit-hallucination", action="store_true", help="Audit hallucination risks")
    ga_parser.add_argument("--check-index", action="store_true", help="Check index references")

    dv_parser = subparsers.add_parser(
        "docs-validate",
        help="治理文档验证统一入口（validate/check-index/sync-refs/full）",
    )
    dv_parser.add_argument(
        "action2",
        nargs="?",
        default="validate",
        choices=["validate", "check-index", "sync-refs", "full"],
        help="验证动作",
    )


def _add_analysis_parsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """增量与静态分析命令。"""
    diff_parser = subparsers.add_parser("diff", help="Incremental check: only changed files vs base ref")
    diff_parser.add_argument("--base", default="HEAD", help="Git ref to diff against (default: HEAD)")

    sc_parser = subparsers.add_parser("semantic-check", help="Run AST-based semantic analysis (tree-sitter)")
    sc_parser.add_argument("--path", type=Path, default=Path("."), help="Path to check")
    sc_parser.add_argument("--lang", help="Language filter")
    sc_parser.add_argument("--jobs", "-j", type=int, help="Parallel workers (default: from [tool.adg].jobs)")

    af_parser = subparsers.add_parser("ast-fix", help="Run AST-based auto-fix on files")
    af_parser.add_argument("--path", type=Path, default=Path("."), help="Path to fix")
    af_parser.add_argument("--dry-run", action="store_true", help="Preview fixes without applying")

    hs_parser = subparsers.add_parser("hallucination-scan", help="Scan for AI hallucination patterns in code")
    hs_parser.add_argument("--path", type=Path, default=Path("."), help="Path to scan")
    hs_parser.add_argument("--lang", help="Language filter")
