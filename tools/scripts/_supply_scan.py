"""supply_runner 扫描域真源（ADR-103）：漏洞扫描、SARIF/文本输出与分发。

供应商类与输出函数为 patch 面，经门面解析（见 ADR-103 决策 2）。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.scripts._supply_formats import _to_sarif_supply_chain
from tools.scripts._supply_ledger import _print_review_ledger_diff, _review_new_failures
from tools.scripts._supply_ledger_outputs import _finalize_review_outputs
from tools.scripts._supply_license import _apply_review_allowlist
from tools.scripts._supply_resolver import _resolve_attr
from tools.scripts.supply_chain import PyPIMetadataClient, ScanResult, Severity, Vulnerability


def _scan_severity_threshold(args: argparse.Namespace) -> tuple[Severity, int]:
    """解析 --fail-on 为严重级别及其序数值。"""
    severity_order = {
        Severity.CRITICAL: 4,
        Severity.HIGH: 3,
        Severity.MEDIUM: 2,
        Severity.LOW: 1,
        Severity.NONE: 0,
    }
    fail_on = Severity(args.fail_on)
    return fail_on, severity_order.get(fail_on, 0)


def _scan_has_failing_vulns(vulnerabilities: list[Vulnerability], threshold: int) -> bool:
    """判断是否存在达到阈值的漏洞。"""
    severity_order = {
        Severity.CRITICAL: 4,
        Severity.HIGH: 3,
        Severity.MEDIUM: 2,
        Severity.LOW: 1,
        Severity.NONE: 0,
    }
    levels = (severity_order.get(v.severity, 0) for v in vulnerabilities)
    return any(lv >= threshold and lv > 0 for lv in levels)


def _scan_vulnerability_dicts(result: ScanResult) -> list[dict[str, object]]:
    """将漏洞列表序列化为 JSON 兼容字典。"""
    return [
        {
            "id": v.id,
            "source": v.source,
            "severity": v.severity.value,
            "package": v.affected_package,
            "version": v.affected_version,
            "fixed_version": v.fixed_version,
            "summary": v.summary,
        }
        for v in result.vulnerabilities
    ]


def _print_scan_text(project_root: Path, result: ScanResult) -> None:
    """文本格式输出扫描结果。"""
    print(f"\n🔒 Supply Chain Scan: {project_root}")
    print(f"  依赖总数: {result.summary['total_dependencies']}")
    print(f"  直接依赖: {result.summary['direct_dependencies']}")
    print(f"  漏洞总数: {result.summary['vulnerabilities']}")
    print(f"    Critical: {result.summary['critical']}")
    print(f"    High:     {result.summary['high']}")
    print(f"    Medium:   {result.summary['medium']}")
    print(f"    Low:      {result.summary['low']}")
    print(f"  许可证问题: {result.summary['license_issues']}")
    print(f"  待复核许可证: {result.summary.get('license_review', 0)}")
    unreachable = result.summary.get("license_review_unreachable", 0)
    unknown = result.summary.get("license_review_unknown", 0)
    if unreachable or unknown:
        print(f"    其中 PyPI 元数据不可达: {unreachable}")
        print(f"    许可证未声明/未知: {unknown}")

    if result.vulnerabilities:
        print("\n📋 漏洞详情:")
        for vuln in result.vulnerabilities:
            print(f"  [{vuln.severity.value.upper()}] {vuln.id}: {vuln.affected_package}@{vuln.affected_version}")
            print(f"    {vuln.summary[:100]}...")
            if vuln.fixed_version:
                print(f"    修复版本: {vuln.fixed_version}")

    if result.license_issues:
        print("\n⚖️  许可证问题:")
        for issue in result.license_issues:
            print(f"  {issue}")

    if result.license_review:
        print("\n🔍 待复核许可证:")
        for issue in result.license_review:
            print(f"  {issue}")


def _output_scan_result(args: argparse.Namespace, project_root: Path, result: ScanResult) -> None:
    """按 --format 输出扫描结果 (text/json/sarif), 支持 --output 落盘。"""

    vuln_dicts = _scan_vulnerability_dicts(result)

    if args.format == "text":
        _print_scan_text(project_root, result)
    elif args.output:
        output_data = {
            "project": str(project_root),
            "scanned_at": result.scanned_at,
            "summary": result.summary,
            "vulnerabilities": vuln_dicts,
            "license_issues": result.license_issues,
            "license_review": result.license_review,
        }
        args.output.write_text(json.dumps(output_data, indent=2, ensure_ascii=False))
        print(f"Results written to {args.output}")
    elif args.format == "json":
        payload = {
            "project": str(project_root),
            "scanned_at": result.scanned_at,
            "summary": result.summary,
            "vulnerabilities": vuln_dicts,
            "license_issues": result.license_issues,
            "license_review": result.license_review,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif args.format == "sarif":
        sarif = _to_sarif_supply_chain(result)
        print(json.dumps(sarif, indent=2))


def _handle_supply_chain_scan(args: argparse.Namespace) -> int:
    """Handle supply-chain scan subcommand."""
    project_root = args.path
    if not project_root.exists():
        print(f"Path not found: {project_root}")
        return 1

    policy_file = getattr(args, "policy_file", None)
    # 传入策略文件时, 许可证策略必须真正生效: 补齐许可证后, 命中禁用
    # 许可证即视为违规 (与漏洞阈值同级阻断)。
    policy = _resolve_attr("_load_license_policy")(policy_file) if policy_file else None
    scanner = _resolve_attr("SupplyChainScanner")(license_policy=policy)
    result = scanner.scan_project(project_root)

    _, fail_level = _scan_severity_threshold(args)
    should_fail = _scan_has_failing_vulns(result.vulnerabilities, fail_level)

    if policy_file:
        _resolve_attr("_resolve_licenses")(scanner, result, PyPIMetadataClient())
        should_fail = should_fail or bool(result.license_issues)
    _apply_review_allowlist(args, result)

    diff = _resolve_attr("_compute_review_ledger_diff")(args, result.summary)
    review_new = _review_new_failures(diff) if getattr(args, "fail_on_review_new", False) else 0
    if review_new:
        should_fail = True
        print(f"❌ License review ratchet: {review_new} new review item(s) vs baseline")
    _finalize_review_outputs(args, project_root, result.scanned_at, result.summary, diff)
    _resolve_attr("_output_scan_result")(args, project_root, result)
    if diff is not None and args.format == "text":
        _print_review_ledger_diff(diff)

    return 1 if should_fail else 0


def _handle_supply_chain(args: argparse.Namespace) -> int:
    """Handle supply-chain command with subcommands."""
    action = args.sc_action

    if action == "scan":
        return _resolve_attr("_handle_supply_chain_scan")(args)
    elif action == "sbom":
        return _resolve_attr("_handle_supply_chain_sbom")(args)
    elif action == "compliance":
        return _resolve_attr("_handle_supply_chain_compliance")(args)
    elif action == "freshness":
        return _resolve_attr("_handle_supply_chain_freshness")(args)
    elif action == "verify":
        return _resolve_attr("_handle_supply_chain_verify")(args)
    else:
        print(f"Unknown supply-chain action: {action}")
        return 1
