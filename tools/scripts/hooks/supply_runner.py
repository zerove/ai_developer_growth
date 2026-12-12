"""Hooks runner: supply-chain / SBOM / auto-fix 命令域实现。

从 hooks_runner.py 拆出（P2-1 结构优化），由原模块 import 复用，
命令行为与拆分前完全一致。
ADR-103 门面：本模块仅再导出各 _supply_* 子模块的真源符号与可 patch 的供应商符号，不再定义业务逻辑。
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from tools.scripts._supply_dispositions import (
    _REVIEW_DISPOSITION_FIELDS,
    _apply_disposition_fields,
    _bump_summary_count,
    _is_due_overdue,
    _load_review_dispositions,
    _merge_review_dispositions,
    _review_sla_flags,
)
from tools.scripts._supply_fix import (
    _build_fix_orchestrator,
    _collect_check_results,
    _compute_fix_totals,
    _fix_result_dicts,
    _handle_auto_fix,
    _print_fix_details,
    _print_fix_text,
)
from tools.scripts._supply_formats import (
    _handle_sbom,
    _handle_supply_chain_sbom,
    _severity_to_sarif_level,
    _to_cyclonedx,
    _to_sarif_supply_chain,
    _to_spdx_tagvalue,
)
from tools.scripts._supply_handlers import (
    _handle_supply_chain_compliance,
    _handle_verify_signature,
    _print_verify_result,
)
from tools.scripts._supply_ledger import (
    _compute_review_ledger_diff,
    _diff_review_ledger,
    _ledger_item_key,
    _load_review_ledger_baseline,
    _print_compliance_text,
    _print_review_ledger_diff,
    _review_new_failures,
    _run_compliance_checks,
)
from tools.scripts._supply_ledger_outputs import (
    _build_review_checklist,
    _build_review_ledger,
    _finalize_review_outputs,
    _output_compliance,
    _write_review_checklist,
    _write_review_ledger,
)
from tools.scripts._supply_license import (
    _apply_review_allowlist,
    _attribute_license_review,
    _filter_review_messages,
    _load_license_policy,
    _load_review_allowlist,
    _partition_review_items,
    _resolve_licenses,
    _review_item_matches_allow,
    _synthesize_review_items,
)
from tools.scripts._supply_scan import (
    _handle_supply_chain,
    _handle_supply_chain_scan,
    _output_scan_result,
    _print_scan_text,
    _scan_has_failing_vulns,
    _scan_severity_threshold,
    _scan_vulnerability_dicts,
)
from tools.scripts._supply_verify import (
    _check_dependency_freshness,
    _handle_supply_chain_freshness,
    _handle_supply_chain_verify,
    _print_freshness_text,
    _print_verify_text,
    _verify_one_dependency,
    _verify_packages,
)
from tools.scripts.auto_fix import AutoFixOrchestrator, FixResult, FixSafetyLevel, FixStrategy
from tools.scripts.rules_engine.models import CheckResult
from tools.scripts.supply_chain import (
    SBOM,
    Dependency,
    LicensePolicy,
    ScanResult,
    Severity,
    SignatureVerifier,
    SupplyChainScanner,
    Vulnerability,
)
from tools.scripts.supply_chain import PyPIMetadataClient as PyPIMetadataClient

logger = logging.getLogger(__name__)

__all__ = [
    "Any",
    "AutoFixOrchestrator",
    "CheckResult",
    "Dependency",
    "FixResult",
    "FixSafetyLevel",
    "FixStrategy",
    "LicensePolicy",
    "Path",
    "PyPIMetadataClient",
    "SBOM",
    "ScanResult",
    "Severity",
    "SignatureVerifier",
    "SupplyChainScanner",
    "Vulnerability",
    "_REVIEW_DISPOSITION_FIELDS",
    "_apply_disposition_fields",
    "_apply_review_allowlist",
    "_attribute_license_review",
    "_bump_summary_count",
    "_build_fix_orchestrator",
    "_build_review_checklist",
    "_build_review_ledger",
    "_check_dependency_freshness",
    "_collect_check_results",
    "_compute_fix_totals",
    "_compute_review_ledger_diff",
    "_diff_review_ledger",
    "_filter_review_messages",
    "_finalize_review_outputs",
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
    "_is_due_overdue",
    "_ledger_item_key",
    "_load_license_policy",
    "_load_review_allowlist",
    "_load_review_dispositions",
    "_load_review_ledger_baseline",
    "_merge_review_dispositions",
    "_output_compliance",
    "_output_scan_result",
    "_partition_review_items",
    "_print_compliance_text",
    "_print_fix_details",
    "_print_fix_text",
    "_print_freshness_text",
    "_print_review_ledger_diff",
    "_print_scan_text",
    "_print_verify_result",
    "_print_verify_text",
    "_resolve_licenses",
    "_review_item_matches_allow",
    "_review_new_failures",
    "_review_sla_flags",
    "_run_compliance_checks",
    "_scan_has_failing_vulns",
    "_scan_severity_threshold",
    "_scan_vulnerability_dicts",
    "_severity_to_sarif_level",
    "_synthesize_review_items",
    "_to_cyclonedx",
    "_to_sarif_supply_chain",
    "_to_spdx_tagvalue",
    "_verify_one_dependency",
    "_verify_packages",
    "_write_review_checklist",
    "_write_review_ledger",
    "argparse",
    "json",
    "logger",
    "logging",
]
