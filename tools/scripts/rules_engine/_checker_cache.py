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


def _init_cache_store(
    use_cache: bool,
    db_path: str | Path,
    *,
    store: CheckStore | None = None,
    rules_hash: str | None = None,
) -> tuple[CheckStore | None, str]:
    """初始化增量缓存。

    ADR-014: 从 check_directory 拆出。失败时 store=None + rules_hash=""
    表示退化为完整检查。

    注入复用：store 非 None 时直接复用该已初始化实例，不再构造新库；
    rules_hash 非 None 时使用注入值不再计算签名。use_cache=False 是总开关，
    此时注入被忽略，恒返回 (None, "")，与现行未注入语义逐字一致。
    """
    if not use_cache:
        return None, ""
    if store is not None:
        if rules_hash is not None:
            return store, rules_hash
        from .store import compute_rules_signature

        return store, compute_rules_signature()
    try:
        from .store import CheckStore as _RealCheckStore
        from .store import compute_rules_signature as _compute

        new_store = _RealCheckStore(db_path)
        return new_store, rules_hash if rules_hash is not None else _compute()
    except Exception as exc:  # noqa: BLE001 - 缓存库不可用属可降级故障，本次退化为完整检查
        logger.warning(f"增量缓存初始化失败，本次退化为完整检查: {type(exc).__name__}: {exc}")
        return None, ""


def _store_db_path(store: object, fallback: str | Path) -> str | Path:
    """并行路径 db_path 取值：注入实例带 db_path 时用它，否则回退参数。"""
    injected = getattr(store, "db_path", None)
    return injected if injected else fallback
