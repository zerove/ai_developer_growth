"""hooks_runner 历史转发表（拆分自 hooks_runner 门面，P2#2）。

原在门面内定义的 ``_FORWARDED_GROUPS``/``_FORWARDED`` 逐字迁入本模块，
供门面 ``__getattr__`` 按需解析转发符号（PEP 562，行为与拆分前一致）。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.scripts.language_registry import Language

_FORWARDED_GROUPS: dict[str, tuple[str, ...]] = {
    "tools.scripts.hooks.basic_checks": (
        "run_format_check",
        "run_lint",
        "run_security",
        "run_tests",
        "run_typecheck",
    ),
    "tools.scripts.hooks.domain_checks": (
        "run_arch_graph",
        "run_governance_audit",
        "run_language_rules",
        "run_pr_review",
        "run_quality_gate",
    ),
    "tools.scripts.hooks.incremental_checks": (
        "get_changed_files",
        "get_staged_files",
        "run_diff_checks",
        "run_pre_commit_checks",
    ),
    "tools.scripts.hooks.misc_runner": (
        "_close_store_quietly",
        "_dep_graph_analyze",
        "_dep_graph_build",
        "_dep_graph_circular",
        "_dep_graph_conflicts",
        "_dep_graph_impact",
        "_emit_or_write",
        "_exception_check_expirations",
        "_exception_list",
        "_exception_request",
        "_exception_review",
        "_exception_sync_gitops",
        "_handle_dashboard",
        "_handle_db_maintain",
        "_handle_dep_graph",
        "_handle_docs_validate",
        "_handle_exception",
        "_handle_install_hooks",
        "_handle_learn",
        "_make_exception_manager",
    ),
    "tools.scripts.hooks.phase_runner": (
        "_print_results_in_order",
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
    ),
    "tools.scripts.hooks.runner_parsers": (
        "_add_analysis_parsers",
        "_add_core_gate_parsers",
        "_add_dep_graph_parsers",
        "_add_doctor_baseline_parsers",
        "_add_exception_dep_parsers",
        "_add_extended_scan_parsers",
        "_add_security_parsers",
        "_add_signature_sbom_parsers",
        "_add_workflow_parsers",
        "_build_parser",
    ),
    "tools.scripts.hooks.supply_runner": (
        "_build_fix_orchestrator",
        "_check_dependency_freshness",
        "_collect_check_results",
        "_fix_result_dicts",
        "_handle_auto_fix",
        "_handle_sbom",
        "_handle_supply_chain",
        "_handle_supply_chain_compliance",
        "_handle_supply_chain_freshness",
        "_handle_supply_chain_sbom",
        "_handle_supply_chain_scan",
        "_handle_supply_chain_verify",
        "_handle_verify_signature",
        "_load_license_policy",
        "_output_compliance",
        "_output_scan_result",
        "_print_compliance_text",
        "_print_fix_text",
        "_print_freshness_text",
        "_print_scan_text",
        "_print_verify_text",
        "_run_compliance_checks",
        "_scan_has_failing_vulns",
        "_scan_severity_threshold",
        "_scan_vulnerability_dicts",
        "_severity_to_sarif_level",
        "_to_cyclonedx",
        "_to_sarif_supply_chain",
        "_to_spdx_tagvalue",
        "_verify_packages",
    ),
    "tools.scripts.hooks.tool_runner": (
        "_build_tool_command",
        "_count_language_files",
        "_detect_project_languages",
        "_excluded_scan_dirs",
        "_execute_tool",
        "_get_jobs_setting",
        "_parse_languages",
        "_run_basic_check_for_languages",
        "_run_format_multi",
        "_run_lint_multi",
        "_run_security_multi",
        "_run_simple",
        "_run_test_multi",
        "_run_tool_for_language",
        "_run_typecheck_multi",
        "_timeout_for_category",
        "_tool_available",
    ),
}

_FORWARDED: dict[str, tuple[str, str]] = {
    name: (module_name, name) for module_name, names in _FORWARDED_GROUPS.items() for name in names
}
_FORWARDED.update(
    {
        "_orig_run_format_check": ("tools.scripts.hooks.basic_checks", "run_format_check"),
        "_orig_run_lint": ("tools.scripts.hooks.basic_checks", "run_lint"),
        "_orig_run_security": ("tools.scripts.hooks.basic_checks", "run_security"),
        "_orig_run_tests": ("tools.scripts.hooks.basic_checks", "run_tests"),
        "_orig_run_typecheck": ("tools.scripts.hooks.basic_checks", "run_typecheck"),
    }
)


# ─── 检查阶段数据定义 ──────────────────────────────────────
# 每个阶段: (名称, 函数名, 是否可并行, 依赖阶段)
# 函数名在运行时通过 globals() 解析，便于测试 mock 与配置化扩展
_CHECK_PHASES: list[tuple[str, str, bool, list[str]]] = [
    ("Lint", "_run_lint_phase", True, []),
    ("Format", "_run_format_phase", True, []),
    ("Type Check", "_run_typecheck_phase", True, []),
    ("Test Suite", "_run_test_phase", False, ["Type Check"]),
    ("Security Scan", "_run_security_phase", False, ["Test Suite"]),
    ("AI Quality Gate", "_run_quality_gate_full", False, ["Type Check"]),
    ("Governance Audit", "_run_governance_audit_full", False, []),
]

# 阶段名到 (函数名, 并行标记, 依赖) 的索引
_PHASE_INDEX: dict[str, tuple[str, bool, list[str]]] = {
    name: (func_name, parallel, deps) for name, func_name, parallel, deps in _CHECK_PHASES
}


# 全局变量存储 full 模式的参数
_full_args: argparse.Namespace | None = None


# 全局变量，供阶段函数使用
_full_langs: list[Language] = []
_full_path: Path = Path(".")


# 基础检查命令 → 可 mock 别名函数名（测试通过 globals() patch 这些名字）
_SIMPLE_COMMANDS = {
    "lint": "run_lint",
    "format": "run_format_check",
    "typecheck": "run_typecheck",
    "test": "run_tests",
    "security": "run_security",
}

# 多语言版本命令（显式指定 --lang 时使用）
_MULTI_COMMANDS = {
    "lint": "_run_lint_multi",
    "format": "_run_format_multi",
    "typecheck": "_run_typecheck_multi",
    "test": "_run_test_multi",
    "security": "_run_security_multi",
}
