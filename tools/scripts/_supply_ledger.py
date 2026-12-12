"""supply_runner 台账域真源（ADR-103）：合规检查与复核台账差分计算。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.scripts.supply_chain import ScanResult, Severity


def _run_compliance_checks(project_root: Path, result: ScanResult) -> dict[str, Any]:
    """执行合规检查: 许可证问题与漏洞阈值。

    阻断项 (passed=False): 明确禁止的许可证 + critical/high 漏洞。
    告警项: 待人工复核的许可证 (未知 / copyleft) + medium 漏洞 ——
    未知许可证不等于违规, 阻断会让任何未声明许可证的项目恒红。
    """
    compliance: dict[str, Any] = {
        "project": str(project_root),
        "scanned_at": result.scanned_at,
        "passed": True,
        "violations": [],
        "warnings": [],
        "summary": result.summary,
    }

    for issue in result.license_issues:
        compliance["violations"].append({"type": "license", "message": issue, "severity": "high"})
        compliance["passed"] = False

    for issue in result.license_review:
        compliance["warnings"].append({"type": "license", "message": issue, "severity": "medium"})

    for vuln in result.vulnerabilities:
        message = f"{vuln.id}: {vuln.affected_package}@{vuln.affected_version} - {vuln.summary}"
        if vuln.severity in (Severity.CRITICAL, Severity.HIGH):
            compliance["violations"].append(
                {"type": "vulnerability", "message": message, "severity": vuln.severity.value}
            )
            compliance["passed"] = False
        elif vuln.severity == Severity.MEDIUM:
            compliance["warnings"].append({"type": "vulnerability", "message": message, "severity": "medium"})

    return compliance


def _print_compliance_text(project_root: Path, compliance: dict[str, Any]) -> None:
    """文本格式输出合规结果。"""
    print(f"\n📋 Supply Chain Compliance: {project_root}")
    print(f"  Status: {'✅ PASSED' if compliance['passed'] else '❌ FAILED'}")
    print(f"  Violations: {len(compliance['violations'])}")
    print(f"  Warnings: {len(compliance['warnings'])}")

    summary = compliance.get("summary", {})
    review = summary.get("license_review", 0)
    if review:
        print(f"  待复核许可证 (license_review): {review}")
        unreachable = summary.get("license_review_unreachable", 0)
        unknown = summary.get("license_review_unknown", 0)
        if unreachable or unknown:
            print(f"    其中 PyPI 元数据不可达: {unreachable}")
            print(f"    许可证未声明/未知: {unknown}")

    if compliance["violations"]:
        print("\n❌ Violations:")
        for v in compliance["violations"]:
            print(f"  [{str(v['severity']).upper()}] {v['message']}")

    if compliance["warnings"]:
        print("\n⚠️ Warnings:")
        for w in compliance["warnings"]:
            print(f"  [{str(w['severity']).upper()}] {w['message']}")


def _ledger_item_key(item: dict[str, object]) -> tuple[str, str, str]:
    """复核台账项稳定键 (ecosystem, name, version)。"""
    return (
        str(item.get("ecosystem", "")),
        str(item.get("name", "")),
        str(item.get("version", "")),
    )


def _load_review_ledger_baseline(path: Path) -> list[dict[str, object]]:
    """加载基线台账 JSON 并返回 items 列表。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        return [it for it in data["items"] if isinstance(it, dict)]
    if isinstance(data, list):
        return [it for it in data if isinstance(it, dict)]
    raise ValueError("invalid ledger format: expected object with items list")


def _diff_review_ledger(
    current_items: list[dict[str, object]], baseline_items: list[dict[str, object]], baseline_path: Path
) -> dict[str, object]:
    """对比当前台账与基线, 返回新增/移除/变更/未变统计。"""
    cur = {_ledger_item_key(it): it for it in current_items}
    base = {_ledger_item_key(it): it for it in baseline_items}
    added_keys = sorted(set(cur) - set(base))
    removed_keys = sorted(set(base) - set(cur))
    common_keys = sorted(set(cur) & set(base))

    def _sig(it: dict[str, object]) -> tuple[str, str, str, str]:
        return (
            str(it.get("cause", "")),
            str(it.get("license", "")),
            str(it.get("policy", "")),
            str(it.get("message", "")),
        )

    changed = []
    unchanged = 0
    for key in common_keys:
        if _sig(cur[key]) != _sig(base[key]):
            changed.append({"key": key, "from": base[key], "to": cur[key]})
        else:
            unchanged += 1

    return {
        "baseline_path": str(baseline_path),
        "added": [cur[k] for k in added_keys],
        "removed": [base[k] for k in removed_keys],
        "changed": changed,
        "unchanged": unchanged,
        "summary": {
            "added": len(added_keys),
            "removed": len(removed_keys),
            "changed": len(changed),
            "unchanged": unchanged,
        },
    }


def _print_review_ledger_diff(diff: dict[str, object]) -> None:
    """文本输出复核台账差异摘要。"""
    raw_summary = diff.get("summary")
    s: dict[str, object] = raw_summary if isinstance(raw_summary, dict) else {}
    print(
        "  License review ledger diff: "
        f"+{s.get('added', 0)} -{s.get('removed', 0)} ~{s.get('changed', 0)} ={s.get('unchanged', 0)}"
    )
    baseline_path = diff.get("baseline_path")
    if baseline_path:
        print(f"    baseline: {baseline_path}")


def _compute_review_ledger_diff(args: argparse.Namespace, summary: dict[str, object]) -> dict[str, object] | None:
    """按需计算复核台账差异并写回 summary。"""
    baseline_path = getattr(args, "review_ledger_baseline", None)
    if not baseline_path:
        return None
    items = summary.get("license_review_items", [])
    if not isinstance(items, list):
        items = []
    baseline_items = _load_review_ledger_baseline(baseline_path)
    diff = _diff_review_ledger([it for it in items if isinstance(it, dict)], baseline_items, baseline_path)
    summary["license_review_diff"] = diff
    return diff


def _review_new_failures(diff: dict[str, object] | None) -> int:
    """返回基线对比中新增的待复核项数量 (用于 ratchet)。"""
    if not diff:
        return 0
    summary = diff.get("summary")
    if not isinstance(summary, dict):
        return 0
    try:
        return int(summary.get("added", 0) or 0)
    except (TypeError, ValueError):
        return 0
