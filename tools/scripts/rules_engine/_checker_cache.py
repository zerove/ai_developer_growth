"""rules_engine.checker 的缓存/结果辅助。"""

from __future__ import annotations

from typing import Any

from .models import CheckResult


def _cache_hit_rate(hits: int | None, misses: int | None) -> float | None:
    """缓存命中率；计数不可知或无缓存操作时返回 None（不臆造 0）。"""
    if hits is None or misses is None:
        return None
    total = hits + misses
    if total <= 0:
        return None
    return hits / total


def _result_payload(result: CheckResult) -> dict[str, Any]:
    """CheckResult →缓存表行负载。"""
    return {
        "language": result.language,
        "passed": result.passed,
        "errors": result.error_count,
        "warnings": result.warning_count,
        "info": result.info_count,
        "issues": [i.to_dict() for i in result.issues],
    }
