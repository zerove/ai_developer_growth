"""supply_runner 台账输出域真源（ADR-103）：台账/清单构建、写出与合规输出。

处置合并依赖处置域 _supply_dispositions；patch 面调用经门面解析（ADR-103 决策 2）。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.scripts._supply_dispositions import _merge_review_dispositions
from tools.scripts._supply_ledger import _print_compliance_text, _print_review_ledger_diff
from tools.scripts._supply_resolver import _resolve_attr


def _build_review_checklist(
    project_root: Path, scanned_at: str, summary: dict[str, object], diff: dict[str, object] | None = None
) -> str:
    """生成周期盘点清单 (Markdown), 聚焦待复核项与处置状态/SLA。"""
    items_raw = summary.get("license_review_items", [])
    items = [it for it in items_raw if isinstance(it, dict)] if isinstance(items_raw, list) else []
    accepted_raw = summary.get("license_review_accepted_items", [])
    accepted = [it for it in accepted_raw if isinstance(it, dict)] if isinstance(accepted_raw, list) else []
    status_summary = summary.get("license_review_status_summary", {})
    status_summary = status_summary if isinstance(status_summary, dict) else {}
    sla_summary = summary.get("license_review_sla_summary", {})
    sla_summary = sla_summary if isinstance(sla_summary, dict) else {}
    lines = [
        "# License Review Checklist",
        "",
        f"- Project: `{project_root}`",
        f"- Scanned at: `{scanned_at}`",
        f"- Pending review items: **{len(items)}**",
        f"- Accepted/allowlisted: **{len(accepted)}**",
        "",
        "## Status Summary",
        "",
        "| Status | Count |",
        "| --- | ---: |",
    ]
    if status_summary:
        for status, count in sorted(status_summary.items()):
            lines.append(f"| {status} | {count} |")
    else:
        lines.append("| pending | 0 |")
    if sla_summary:
        lines.extend(["", "## SLA / Owner Constraints", "", "| Flag | Count |", "| --- | ---: |"])
        for flag, count in sorted(sla_summary.items()):
            lines.append(f"| {flag} | {count} |")
    lines.extend(["", "## Pending Items", ""])
    if items:
        for it in items:
            status = it.get("review_status", "pending")
            name = f"{it.get('ecosystem', '?')}:{it.get('name', '?')}@{it.get('version', '?')}"
            cause = it.get("cause", "unknown")
            lic = it.get("license")
            owner = it.get("owner") or "unassigned"
            disposition = it.get("disposition") or "needs review"
            mark = "x" if status in {"accepted", "resolved", "waived"} else " "
            lines.append(f"- [{mark}] **{name}** — status: `{status}`, cause: `{cause}`, license: `{lic}`")
            lines.append(f"  - disposition: {disposition}; owner: {owner}")
            due_at = it.get("due_at")
            if due_at:
                lines.append(f"  - due_at: {due_at}")
            flags = it.get("sla_flags")
            if isinstance(flags, list) and flags:
                lines.append(f"  - sla_flags: {', '.join(str(f) for f in flags)}")
            note = it.get("note")
            if note:
                lines.append(f"  - note: {note}")
            ticket = it.get("ticket")
            if ticket:
                lines.append(f"  - ticket: {ticket}")
    else:
        lines.append("- [x] No pending license review items.")
    if diff and isinstance(diff.get("summary"), dict):
        ds = diff["summary"]
        ds_map: dict[str, object] = ds if isinstance(ds, dict) else {}
        lines.extend(
            [
                "",
                "## Baseline Diff",
                "",
                f"- added: {ds_map.get('added', 0)}, removed: {ds_map.get('removed', 0)}, "
                f"changed: {ds_map.get('changed', 0)}, unchanged: {ds_map.get('unchanged', 0)}",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def _build_review_ledger(
    project_root: Path, scanned_at: str, summary: dict[str, object], diff: dict[str, object] | None = None
) -> dict[str, object]:
    """构建 license review 复核台账 (机器可读, 便于周期盘点与对比)。"""
    items = summary.get("license_review_items", [])
    items = items if isinstance(items, list) else []
    ledger_summary: dict[str, object] = {
        "license_review": summary.get("license_review", 0),
        "license_review_unreachable": summary.get("license_review_unreachable", 0),
        "license_review_unknown": summary.get("license_review_unknown", 0),
        "total_items": len(items),
    }
    accepted = summary.get("license_review_accepted", 0)
    if accepted:
        ledger_summary["license_review_accepted"] = accepted
    status_summary = summary.get("license_review_status_summary")
    if isinstance(status_summary, dict) and status_summary:
        ledger_summary["status"] = status_summary
    sla_summary = summary.get("license_review_sla_summary")
    if isinstance(sla_summary, dict) and sla_summary:
        ledger_summary["sla"] = sla_summary
    ledger: dict[str, object] = {
        "project": str(project_root),
        "scanned_at": scanned_at,
        "summary": ledger_summary,
        "items": items,
    }
    accepted_items = summary.get("license_review_accepted_items")
    if isinstance(accepted_items, list) and accepted_items:
        ledger["accepted_items"] = accepted_items
    if diff is not None:
        ledger["diff"] = diff
    return ledger


def _write_review_ledger(
    args: argparse.Namespace,
    project_root: Path,
    scanned_at: str,
    summary: dict[str, object],
    diff: dict[str, object] | None = None,
) -> None:
    """按需写出 license review 复核台账 JSON (兼容旧调用)。"""
    _merge_review_dispositions(args, summary)
    ledger_path = getattr(args, "review_ledger", None)
    if not ledger_path:
        return
    ledger = _build_review_ledger(project_root, scanned_at, summary, diff)
    ledger_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False))
    print(f"License review ledger written to {ledger_path}")


def _write_review_checklist(
    args: argparse.Namespace,
    project_root: Path,
    scanned_at: str,
    summary: dict[str, object],
    diff: dict[str, object] | None = None,
) -> None:
    """按需写出 license review 周期盘点清单 (Markdown)。"""
    checklist_path = getattr(args, "review_checklist", None)
    if not checklist_path:
        return
    checklist = _build_review_checklist(project_root, scanned_at, summary, diff)
    checklist_path.write_text(checklist, encoding="utf-8")
    print(f"License review checklist written to {checklist_path}")


def _finalize_review_outputs(
    args: argparse.Namespace,
    project_root: Path,
    scanned_at: str,
    summary: dict[str, object],
    diff: dict[str, object] | None = None,
) -> dict[str, object]:
    """合并处置状态并写出复核台账/盘点清单。"""
    _merge_review_dispositions(args, summary)
    ledger_path = getattr(args, "review_ledger", None)
    if ledger_path:
        ledger = _build_review_ledger(project_root, scanned_at, summary, diff)
        ledger_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False))
        print(f"License review ledger written to {ledger_path}")
    _resolve_attr("_write_review_checklist")(args, project_root, scanned_at, summary, diff)
    return summary


def _output_compliance(
    args: argparse.Namespace,
    project_root: Path,
    compliance: dict[str, Any],
    diff: dict[str, object] | None = None,
) -> None:
    """按 --format 输出合规报告。"""

    if args.format == "text":
        _print_compliance_text(project_root, compliance)
        if diff is not None:
            _print_review_ledger_diff(diff)
    elif args.format == "json":
        print(json.dumps(compliance, indent=2, ensure_ascii=False))

    _resolve_attr("_finalize_review_outputs")(
        args, project_root, str(compliance.get("scanned_at", "")), compliance.get("summary", {}), diff
    )
    if args.output:
        args.output.write_text(json.dumps(compliance, indent=2, ensure_ascii=False))
        print(f"Compliance report written to {args.output}")
