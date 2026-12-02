"""Aggregation and output helpers for ``tools.scripts.rule_tracker`` (ADR-088 split)."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from typing import Any


def _count_by_severity(results: list[Any]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for r in results:
        for issue in r.get("issues", []):
            counts[issue.get("severity", "unknown")] += 1
    return dict(counts)


def _count_by_rule(results: list[Any]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for r in results:
        for issue in r.get("issues", []):
            counts[issue.get("rule_id", "unknown")] += 1
    return dict(counts)


def _parse_record_line(line: str) -> dict[str, Any] | None:
    """解析单行 JSON 记录, 失败或空行返回 None.

    V2.19 P3-28 拆分: 从 _load_records (B=8) 抽出.
    """
    line = line.strip()
    if not line:
        return None
    try:
        return json.loads(line)
    except (json.JSONDecodeError, KeyError):
        return None


def _is_within_window(record: dict[str, Any], cutoff: float | None) -> bool:
    """检查 record 时间戳是否在 cutoff 之后.

    V2.19 P3-28 拆分: 从 _load_records (B=8) 抽出.
    返回 True 表示保留:
    - cutoff 为 None (不需过滤) → 保留
    - 缺 timestamp / ts 解析失败 / ts < cutoff → 剔除 (原 KeyError 行为)
    - ts >= cutoff → 保留
    """
    if cutoff is None:
        return True
    raw_ts = record.get("timestamp", "")
    if not isinstance(raw_ts, str):
        return False  # 缺 timestamp 严格剔除 (匹配原 KeyError 行为)
    try:
        ts = datetime.fromisoformat(raw_ts).timestamp()
    except ValueError:
        return False
    return ts >= cutoff


def _aggregate_record(
    rec: dict[str, Any],
    rule_counts: dict[str, int],
    severity_counts: dict[str, int],
    lang_counts: dict[str, int],
) -> int:
    """聚合单条记录到 3 个 dict 累加器, 返回 total_issues 增量.

    V2.19 P3-29 拆分: 从 _aggregate_records (B=6) 抽出.
    """
    summary = rec.get("summary", {})
    total = summary.get("total_issues", 0)

    for rule_id, count in summary.get("by_rule", {}).items():
        rule_counts[rule_id] += count
    for sev, count in summary.get("by_severity", {}).items():
        severity_counts[sev] += count

    # lang_counts: 从 rule_id 前缀提取 (e.g. "py-E501" -> "py")
    for rule_id, count in summary.get("by_rule", {}).items():
        parts = rule_id.split("-")
        if len(parts) >= 2:
            lang_counts[parts[0]] += count

    return int(total)


def _build_trend_point(rec: dict[str, Any]) -> tuple[str, int]:
    """构造 (date_str, total_issues) trend 点.

    V2.19 P3-29 拆分: 从 _aggregate_records (B=6) 抽出.
    date_str 取 timestamp 前 10 字符 (YYYY-MM-DD).
    """
    summary = rec.get("summary", {})
    return rec["timestamp"][:10], int(summary.get("total_issues", 0))


def _print_json_report(stats: dict[str, Any]) -> None:
    """Print report in JSON format."""
    print(
        json.dumps(
            {
                "records": stats["records_count"],
                "total_issues": stats["total_issues"],
                "by_rule": dict(sorted(stats["rule_counts"].items(), key=lambda x: -int(x[1]))),
                "by_severity": dict(stats["severity_counts"]),
                "by_language": dict(sorted(stats["lang_counts"].items(), key=lambda x: -int(x[1]))),
            },
            indent=2,
        )
    )
