"""supply_runner 处理器域真源（ADR-103）：合规处理器与签名验证处理器。

patch 面（扫描器类、策略/归因/输出函数）经门面解析，见 ADR-103 决策 2。
"""

from __future__ import annotations

import argparse
from typing import Any

from tools.scripts._supply_ledger import _review_new_failures, _run_compliance_checks
from tools.scripts._supply_ledger_outputs import _finalize_review_outputs
from tools.scripts._supply_license import _apply_review_allowlist
from tools.scripts._supply_resolver import _resolve_attr
from tools.scripts.supply_chain import PyPIMetadataClient


def _handle_supply_chain_compliance(args: argparse.Namespace) -> int:
    """Handle supply-chain compliance subcommand."""
    project_root = args.path
    if not project_root.exists():
        print(f"Path not found: {project_root}")
        return 1

    # 策略文件必须真正生效: 允许/禁止清单要参与许可证判定, 否则白名单形同虚设。
    policy = _resolve_attr("_load_license_policy")(args.policy_file)
    scanner = _resolve_attr("SupplyChainScanner")(license_policy=policy)
    result = scanner.scan_project(project_root)

    _resolve_attr("_resolve_licenses")(scanner, result, PyPIMetadataClient())
    _apply_review_allowlist(args, result)
    compliance = _run_compliance_checks(project_root, result)
    diff = _resolve_attr("_compute_review_ledger_diff")(args, result.summary)
    if diff is not None:
        compliance["license_review_diff"] = diff
    review_new = _review_new_failures(diff) if getattr(args, "fail_on_review_new", False) else 0
    if review_new:
        compliance["passed"] = False
        compliance["violations"].append(
            {
                "type": "license_review",
                "message": f"New license review items vs baseline: {review_new}",
                "severity": "high",
            }
        )
    _finalize_review_outputs(
        args, project_root, str(compliance.get("scanned_at", "")), compliance.get("summary", {}), diff
    )
    _resolve_attr("_output_compliance")(args, project_root, compliance, diff)

    return 0 if compliance["passed"] else 1


def _handle_verify_signature(args: argparse.Namespace) -> int:
    """Handle verify-signature command (V2.21 P5-64 拆分: 抽 _print_verify_result)."""
    from tools.scripts.supply_chain import SignatureVerifier

    verifier = SignatureVerifier()

    if args.cosign:
        result = verifier.verify_cosign_signature(args.cosign, args.cosign_key)
        _print_verify_result("Cosign verification", args, result, image_or_package=args.cosign)
        return 0 if result["verified"] else 1

    if args.slsa:
        result = verifier.verify_slsa_provenance(args.slsa)
        _print_verify_result("SLSA provenance verification", args, result, image_or_package=args.slsa)
        return 0 if result["verified"] else 1

    print("Specify --cosign or --slsa")
    return 1


def _print_verify_result(
    label: str,
    args: argparse.Namespace,
    result: dict[str, Any],
    image_or_package: str,
) -> None:
    """打印签名验证结果 (text/json 两种格式, 模块级 helper).

    Args:
        label: 标签 ("Cosign verification" 或 "SLSA provenance verification")
        args: argparse Namespace (含 format)
        result: 验证结果字典 (含 verified/output/error/message)
        image_or_package: 镜像名 (cosign) 或包名 (slsa)
    """
    if args.format == "text":
        status = "✅ Verified" if result["verified"] else "❌ Failed"
        print(f"{label}: {status}")
        print(f"Package: {image_or_package}")
        if result.get("output"):
            print(f"Output: {result['output']}")
        if result.get("error"):
            print(f"Error: {result['error']}")
        if "message" in result:
            print(f"Message: {result['message']}")
    elif args.format == "json":
        import json

        print(json.dumps(result, indent=2))
