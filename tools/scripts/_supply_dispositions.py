"""supply_runner 处置域真源（ADR-103）：处置记录加载、SLA 标记与合并。

处置字段清单 _REVIEW_DISPOSITION_FIELDS 的真源在此（门面再导出）。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.scripts._supply_ledger import _ledger_item_key


def _load_review_dispositions(path: Path | None) -> dict[tuple[str, str, str], dict[str, object]]:
    """加载复核处置/状态记录, 按 (ecosystem,name,version) 建索引。"""
    if not path or not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8")
    data: object
    if path.suffix.lower() in {".yaml", ".yml"}:
        import yaml

        data = yaml.safe_load(raw)
    else:
        data = json.loads(raw)
    if isinstance(data, dict):
        records = data.get("dispositions", data.get("items", []))
    elif isinstance(data, list):
        records = data
    else:
        records = []
    index: dict[tuple[str, str, str], dict[str, object]] = {}
    if not isinstance(records, list):
        return index
    for rec in records:
        if not isinstance(rec, dict):
            continue
        key = _ledger_item_key(rec)
        if key == ("", "", ""):
            continue
        index[key] = rec
    return index


def _is_due_overdue(due_at: object, now_date: str) -> bool:
    """best-effort 判断 due_at 是否逾期 (仅比较日期前缀 YYYY-MM-DD)。"""
    if not due_at:
        return False
    text = str(due_at).strip()
    if len(text) < 10:
        return False
    try:
        return text[:10] < now_date[:10]
    except (TypeError, AttributeError):  # noqa: BLE001 -- 字符串切片比较边界，异常时视为未逾期（best-effort）
        return False


def _review_sla_flags(item: dict[str, object], now_date: str) -> list[str]:
    """计算待复核项 SLA/owner 约束提示。"""
    status = str(item.get("review_status", "pending"))
    if status in {"accepted", "resolved", "waived"}:
        return []
    flags: list[str] = []
    if not item.get("owner"):
        flags.append("owner_missing")
    due_at = item.get("due_at")
    if not due_at:
        flags.append("sla_missing")
    elif _is_due_overdue(due_at, now_date):
        flags.append("sla_overdue")
    return flags


_REVIEW_DISPOSITION_FIELDS = ("disposition", "owner", "note", "updated_at", "due_at", "ticket")


def _apply_disposition_fields(item: dict[str, object], rec: dict[str, object]) -> None:
    """将处置记录字段写入台账项。"""
    for field in _REVIEW_DISPOSITION_FIELDS:
        if field in rec and rec.get(field) is not None:
            item[field] = rec[field]


def _bump_summary_count(counts: dict[str, int], key: str) -> None:
    counts[key] = counts.get(key, 0) + 1


def _merge_review_dispositions(args: argparse.Namespace, summary: dict[str, object]) -> None:
    """将处置/状态记录合并到 license_review_items, 生成状态/SLA 摘要。"""
    import datetime

    now_date = datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat()
    items_raw = summary.get("license_review_items", [])
    items = [it for it in items_raw if isinstance(it, dict)] if isinstance(items_raw, list) else []
    dispositions = _load_review_dispositions(getattr(args, "review_dispositions", None))
    merged: list[dict[str, object]] = []
    status_counts: dict[str, int] = {}
    cause_counts: dict[str, int] = {}
    sla_counts: dict[str, int] = {}
    for raw in items:
        item = dict(raw)
        rec = dispositions.get(_ledger_item_key(item), {})
        item["review_status"] = str(
            rec.get("status") or item.get("status") or ("accepted" if item.get("accepted") else "pending")
        )
        _apply_disposition_fields(item, rec)
        for flag in _review_sla_flags(item, now_date):
            item.setdefault("sla_flags", [])
            if isinstance(item["sla_flags"], list):
                item["sla_flags"].append(flag)
            _bump_summary_count(sla_counts, flag)
        merged.append(item)
        _bump_summary_count(status_counts, str(item["review_status"]))
        _bump_summary_count(cause_counts, str(item.get("cause", "unknown")))

    accepted_raw = summary.get("license_review_accepted_items", [])
    accepted_items = [it for it in accepted_raw if isinstance(it, dict)] if isinstance(accepted_raw, list) else []
    for raw in accepted_items:
        item = dict(raw)
        rec = dispositions.get(_ledger_item_key(item), {})
        item["review_status"] = str(rec.get("status") or "accepted")
        _apply_disposition_fields(item, rec)
        _bump_summary_count(status_counts, str(item["review_status"]))
        _bump_summary_count(cause_counts, str(item.get("cause", "unknown")))

    summary["license_review_items"] = merged
    summary["license_review_status_summary"] = status_counts
    summary["license_review_cause_summary"] = cause_counts
    if sla_counts:
        summary["license_review_sla_summary"] = sla_counts
    if dispositions:
        summary["license_review_dispositions_applied"] = len(dispositions)
