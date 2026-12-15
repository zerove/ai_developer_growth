"""目录级检查编排（ADR-141: 自 checker 逐字拆出 check_directory）。

统计填充两段已逐字抽为 _empty_stats/_fill_stats，使 check_directory 本体
落入 50 行上限内；主体逻辑与注释逐字保留。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts.app_config import get_setting
from tools.scripts.rules_engine.logger import logger

from ._checker_arch import _run_architecture_analysis
from ._checker_cache import _cache_hit_rate, _init_cache_store, _store_db_path
from ._checker_markers import _discover_target_files
from ._checker_rules import _load_directory_rules
from ._checker_runner import _check_files_parallel, _check_files_serial  # noqa: F401
from .models import CheckResult

if TYPE_CHECKING:
    from .store import CheckStore

_CACHE_ENGINE_ID = "rules_engine_check_store"
_CACHE_REASON_DISABLED = "cache_disabled"


def _facade_attr(name: str) -> Any:
    """经 checker 门面模块取当前绑定。"""
    facade = sys.modules.get("tools.scripts.rules_engine.checker")
    if facade is not None and name in facade.__dict__:
        return facade.__dict__[name]
    raise KeyError(name)


def _empty_stats(stats: dict[str, Any], use_cache: bool) -> None:
    """目录不存在时的空统计（逐字自 check_directory 头部）。"""
    stats.clear()
    stats.update(
        {
            "files_checked": 0,
            "use_cache": bool(use_cache),
            "cache_supported": True,
            "cache_engine": _CACHE_ENGINE_ID,
            "cache_reason": None if use_cache else _CACHE_REASON_DISABLED,
            "cache_initialized": False,
            "cache_degraded": None,
            "cache_hits": None,
            "cache_misses": None,
            "cache_hit_rate": None,
            "parallel": False,
            "jobs": 0,
        }
    )


def _fill_stats(
    stats: dict[str, Any],
    *,
    files: list[Path],
    use_cache: bool,
    cache_degraded: int,
    cache_stats: dict[str, int | None],
    parallel: bool,
    effective_jobs: int,
    store: object,
) -> None:
    """填充目录检查统计（逐字自 check_directory 尾部）。"""
    hits = cache_stats.get("cache_hits")
    misses = cache_stats.get("cache_misses")
    cache_degraded_out: int | None = cache_degraded
    # 缓存未启用时返回 null，不臆造 0；并行/串行在启用缓存时返回 worker 聚合的真实计数
    if not use_cache:
        hits = None
        misses = None
        cache_degraded_out = None
    stats.clear()
    stats.update(
        {
            "files_checked": len(files),
            "use_cache": bool(use_cache),
            "cache_supported": True,
            "cache_engine": _CACHE_ENGINE_ID,
            "cache_reason": None if use_cache else _CACHE_REASON_DISABLED,
            "cache_initialized": store is not None,
            "cache_degraded": cache_degraded_out,
            "cache_hits": hits,
            "cache_misses": misses,
            "cache_hit_rate": _cache_hit_rate(hits, misses),
            "parallel": parallel,
            "jobs": effective_jobs,
        }
    )


def _dispatch_checks(
    files: list[Path],
    rules: dict[str, Any] | None,
    store: CheckStore | None,
    rules_hash: str,
    *,
    semantic: bool,
    run_linters: bool,
    use_cache: bool,
    db_path: str | Path,
    effective_jobs: int,
) -> tuple[list[Any], int, dict[str, int | None], bool]:
    """串行/并行分派（逐字自 check_directory 中段抽出）。"""
    cache_stats: dict[str, int | None] = {"cache_hits": None, "cache_misses": None}
    parallel = False
    if len(files) <= 4 or effective_jobs <= 1:
        checked, cache_degraded, cache_stats = _facade_attr("_check_files_serial")(
            files, rules, store, rules_hash, semantic, run_linters
        )
    else:
        parallel = True
        checked, cache_degraded, cache_stats = _facade_attr("_check_files_parallel")(
            files,
            rules,
            store,
            rules_hash,
            _store_db_path(store, db_path),
            use_cache,
            semantic,
            run_linters,
            effective_jobs,
        )
    return checked, cache_degraded, cache_stats, parallel


def _effective_jobs(jobs: int | None) -> int:
    """有效 jobs（逐字自 check_directory 的 P-01 回退逻辑）。"""
    # P-01: jobs 未显式指定时回退到 [tool.adg] jobs 配置（默认 4），
    # 避免 CLI 默认 jobs=1 导致目录级检查始终串行。
    effective_jobs = jobs if jobs and jobs > 0 else int(str(get_setting("jobs", default=4) or 4))
    return max(1, effective_jobs)


def _finish_directory(
    results: list[CheckResult],
    checked: list[CheckResult],
    dirpath: Path,
    *,
    use_cache: bool,
    cache_degraded: int,
    stats: dict[str, Any] | None,
    files: list[Path],
    cache_stats: dict[str, int | None],
    parallel: bool,
    effective_jobs: int,
    store: object,
) -> list[CheckResult]:
    """收尾（逐字自 check_directory 尾部抽出）：合并结果、降级告警、统计填充。"""
    results.extend(checked)
    results.extend(_run_architecture_analysis(dirpath))

    if use_cache and cache_degraded:
        logger.warning(f"本次运行缓存降级 {cache_degraded} 次（读取/写入失败已回退完整检查）")

    if stats is not None:
        _fill_stats(
            stats,
            files=files,
            use_cache=use_cache,
            cache_degraded=cache_degraded,
            cache_stats=cache_stats,
            parallel=parallel,
            effective_jobs=effective_jobs,
            store=store,
        )

    return results


def check_directory(
    dirpath: Path,
    rules: dict[str, Any] | None = None,
    languages: list[str] | None = None,
    jobs: int | None = None,
    semantic: bool = False,
    run_linters: bool = True,
    use_cache: bool = False,
    db_path: str | Path = "adg_quality.db",
    stats: dict[str, Any] | None = None,
    store: CheckStore | None = None,
    rules_hash: str | None = None,
) -> list[CheckResult]:
    """Check all files in a directory.

    Args:
        dirpath: Directory to check.
        rules: Rules dict. Auto-loaded if None.
        languages: Filter to these languages only.
        jobs: Number of parallel workers (None/<=0 = use configured default from [tool.adg] jobs, default 4).
        semantic: Enable AST-based semantic analysis.
        run_linters: Run external linters (ruff/eslint) per file.
        use_cache: 启用增量缓存（mtime+size 未变则复用上次结果）。
        db_path: 统一存储数据库路径（use_cache=True 时使用）。
        stats: 可选出参，填充可观测统计（files_checked/use_cache/cache_* 等）；未启用缓存时 cache 计数为 null。
        store: 可选注入已初始化缓存实例，复用跳过重复建库；仅 use_cache=True 时生效（False 时忽略注入）。
        rules_hash: 可选注入规则签名，与 store 配套复用；单独注入时仍建库但跳过签名计算。
    """
    results: list[CheckResult] = []

    if not dirpath.exists() or not dirpath.is_dir():
        if stats is not None:
            _empty_stats(stats, use_cache)
        return results

    rules = _load_directory_rules(dirpath, rules)
    files = _discover_target_files(dirpath, languages)
    store, rules_hash = _init_cache_store(use_cache, db_path, store=store, rules_hash=rules_hash)
    effective_jobs = _effective_jobs(jobs)

    checked, cache_degraded, cache_stats, parallel = _dispatch_checks(
        files,
        rules,
        store,
        rules_hash,
        semantic=semantic,
        run_linters=run_linters,
        use_cache=use_cache,
        db_path=db_path,
        effective_jobs=effective_jobs,
    )

    return _finish_directory(
        results,
        checked,
        dirpath,
        use_cache=use_cache,
        cache_degraded=cache_degraded,
        stats=stats,
        files=files,
        cache_stats=cache_stats,
        parallel=parallel,
        effective_jobs=effective_jobs,
        store=store,
    )
