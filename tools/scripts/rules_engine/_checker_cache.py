"""rules_engine.checker 的缓存/结果辅助。"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from .logger import logger
from .models import CheckResult

if TYPE_CHECKING:
    from .store import CheckStore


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


def _init_cache_store(use_cache: bool, db_path: str | Path) -> tuple[CheckStore | None, str]:
    """初始化增量缓存。

    ADR-014: 从 check_directory 拆出。失败时 store=None + rules_hash=""
    表示退化为完整检查。
    """
    store = None
    rules_hash = ""
    if use_cache:
        try:
            from .store import CheckStore, compute_rules_signature

            store = CheckStore(db_path)
            rules_hash = compute_rules_signature()
        except Exception as exc:  # noqa: BLE001 - 缓存库不可用属可降级故障，本次退化为完整检查
            store = None
            logger.warning(f"增量缓存初始化失败，本次退化为完整检查: {type(exc).__name__}: {exc}")
    return store, rules_hash
