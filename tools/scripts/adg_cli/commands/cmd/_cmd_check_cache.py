"""缓存簇（拆分自 cmd_check 门面，ADR-135）。

``get_setting``/``FileCheckCache`` 经门面解析（``_facade``，
ADR-103 范式），保 monkeypatch 面；同簇互调经门面解析。
"""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING, Any

from tools.scripts.adg_cli._cache import (
    CACHE_ENGINE_ID,
    CACHE_REASON_DISABLED,
    CACHE_REASON_INIT_FAILED,
    effective_rules_signature,
    hit_rate,
)

if TYPE_CHECKING:
    from tools.scripts.adg_cli._cache import FileCheckCache

from ._shared import Path


def _facade() -> Any:
    """解析 cmd_check 门面模块（ADR-103 解析器模式）。"""
    return sys.modules.get("tools.scripts.adg_cli.commands.cmd.cmd_check") or sys.modules[__name__]


def _resolve_cache_db_path(target: Path) -> Path:
    """缓存库路径：`[tool.adg].cache_db` > `<项目目录>/.adg/adg_check_cache.db`。"""
    configured = _facade().get_setting("cache_db", "")
    if isinstance(configured, str) and configured.strip():
        candidate = Path(configured.strip()).expanduser()
        return candidate if candidate.is_absolute() else Path.cwd() / candidate
    root = target if target.is_dir() else target.parent
    return root / ".adg" / "adg_check_cache.db"


def _build_cache(
    args: argparse.Namespace, rules: dict[str, object], severity: str | None, target: Path
) -> tuple[FileCheckCache | None, str | None]:
    """按 `--cache` 构建文件级缓存；返回 (缓存实例, 失败原因)。

    默认关闭（不产生磁盘产物）；用户显式开启但存储不可用时给出显式原因，
    而不是静默退化成"没有缓存"。
    """
    if not getattr(args, "cache", False):
        return None, None
    db_path = _facade()._resolve_cache_db_path(target)
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        signature = effective_rules_signature(rules, severity)
        return _facade().FileCheckCache(db_path, signature), None
    except Exception as exc:  # noqa: BLE001 - 缓存不可用属可降级故障
        print(f"Warning: cache init failed, running without cache: {exc}", file=sys.stderr)
        return None, CACHE_REASON_INIT_FAILED


def _cache_meta(cache: FileCheckCache | None, failure_reason: str | None = None) -> dict[str, object]:
    """缓存状态 meta（与 rules_engine / hooks 同一套词汇表）。

    计数不可知一律 `None`（不臆造 0）；`cache_reason` 说明未启用/不可用的原因。
    """
    if cache is None:
        return {
            "use_cache": False,
            "cache_supported": True,
            "cache_engine": CACHE_ENGINE_ID,
            "cache_initialized": False,
            "cache_degraded": None,
            "cache_hits": None,
            "cache_misses": None,
            "cache_hit_rate": None,
            "cache_reason": failure_reason or CACHE_REASON_DISABLED,
        }
    return {
        "use_cache": True,
        "cache_supported": True,
        "cache_engine": CACHE_ENGINE_ID,
        "cache_initialized": True,
        "cache_degraded": cache.degraded,
        "cache_hits": cache.hits,
        "cache_misses": cache.misses,
        "cache_hit_rate": hit_rate(cache.hits, cache.misses),
        "cache_reason": None,
    }
