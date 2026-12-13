"""目录检查运行原语（ADR-141: 自 checker 逐字拆出）。

_check_with_cache / _check_files_serial / _check_files_parallel。
跨域解析经门面：_check_with_cache 经 checker 门面取当前 check_file/_check_with_cache
绑定保替身面；_check_files_serial 经门面取 _check_with_cache（tests 直接 patch
tools.scripts.rules_engine.checker._check_with_cache）。
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts.rules_engine.logger import logger

from ._checker_cache import _result_payload as _result_payload
from ._checker_file import check_file as _check_file_impl
from ._checker_linters import _batched_linters as _batched_linters
from ._checker_markers import _detect_language as _detect_language
from .models import CheckResult, Issue

if TYPE_CHECKING:
    from .store import CheckStore


def _facade_attr(name: str) -> Any:
    """经 checker 门面模块取当前绑定（活属性，替身可换）。"""
    facade = sys.modules.get("tools.scripts.rules_engine.checker")
    if facade is not None and name in facade.__dict__:
        return facade.__dict__[name]
    return _check_file_impl


def _check_with_cache(
    filepath: Path,
    lang: str,
    rules: dict[str, Any] | None,
    store: CheckStore | None,
    rules_hash: str,
    semantic: bool,
    run_linters: bool,
    commit: bool = True,
) -> tuple[CheckResult, bool, bool | None]:
    """单文件检查（带缓存），返回 (CheckResult, cache_degraded, cache_hit)。

    cache_hit: True 命中缓存，False 未命中/未使用缓存路径，None 缓存未启用。
    ADR-014: 从 check_directory 拆出 cache logic。store=None 时退化为完整检查。
    """
    cache_degraded = False
    cache_enabled = store is not None
    # semantic / run_linters 会改变结果却不在 store 的键里 (键仅 file+mtime+size+rules_hash),
    # 导致 run_linters=False 跑出的无 linter 结果会被后续 run_linters=True 复用并静默丢失
    # 全部 linter 问题。两者并入签名, 无需改表结构。
    cache_signature = f"{rules_hash}:s{int(semantic)}:l{int(run_linters)}"
    if store is not None:
        try:
            stat = filepath.stat()
            cached = store.get_cached_result(str(filepath), stat.st_mtime, stat.st_size, cache_signature)
            if cached is not None:
                issues = [Issue(**i) for i in cached["issues"]]
                return (
                    CheckResult(file=str(filepath), issues=issues, language=cached["language"]),
                    False,
                    True,
                )
        except Exception as exc:  # noqa: BLE001 - 缓存条目损坏时重算，不影响检查结论
            cache_degraded = True
            logger.debug(f"缓存读取失败，回退完整检查 {filepath}: {exc}")
    result = _facade_attr("check_file")(filepath, rules, lang, semantic=semantic, run_linters=run_linters)
    if store is not None and not result.skipped:
        try:
            stat = filepath.stat()
            store.set_cached_result(
                str(filepath),
                stat.st_mtime,
                stat.st_size,
                _result_payload(result),
                cache_signature,
                commit=commit,
            )
        except Exception as exc:  # noqa: BLE001 - 缓存写入失败仅丢性能，检查结论已得出
            cache_degraded = True
            logger.debug(f"缓存写入失败（不影响检查结果）{filepath}: {exc}")
    return result, cache_degraded, (False if cache_enabled else None)


def _check_files_serial(
    files: list[Path],
    rules: dict[str, Any] | None,
    store: CheckStore | None,
    rules_hash: str,
    semantic: bool,
    run_linters: bool,
) -> tuple[list[CheckResult], int, dict[str, int | None]]:
    """串行检查（小集合 jobs<=1 或 files<=4）。

    返回 (results, cache_degraded, cache_stats)。
    ADR-014: 从 check_directory 拆出。
    """
    results: list[CheckResult] = []
    degraded = 0
    hits = 0
    misses = 0
    with _batched_linters(files, run_linters):
        for filepath in files:
            result, was_degraded, cache_hit = _facade_attr("_check_with_cache")(
                filepath,
                _detect_language(filepath),
                rules,
                store,
                rules_hash,
                semantic,
                run_linters,
                commit=False,
            )
            if was_degraded:
                degraded += 1
            if cache_hit is True:
                hits += 1
            elif cache_hit is False:
                misses += 1
            # Phase 33b-13 fix (ADR-053): 不再静默过滤 skipped 文件, 让 report_generator 输出 notApplicable
            results.append(result)
        if store is not None:
            store.commit()
    return results, degraded, {"cache_hits": hits, "cache_misses": misses}


def _check_files_parallel(
    files: list[Path],
    rules: dict[str, Any] | None,
    store: CheckStore | None,
    rules_hash: str,
    db_path: str | Path,
    use_cache: bool,
    semantic: bool,
    run_linters: bool,
    jobs: int,
) -> tuple[list[CheckResult], int, dict[str, int | None]]:
    """并行检查（ProcessPoolExecutor + worker 缓存）。

    返回 (results, cache_degraded, cache_stats)，与 _check_files_serial 对齐。
    cache_stats: cache_hits/cache_misses；未启用缓存时返回 0/0（无缓存操作）。

    ADR-014: 从 check_directory 拆出。worker 进程各自独立 SQLite 连接，
    WAL 模式下并发写安全。
    """
    from collections.abc import Iterator
    from concurrent.futures import ProcessPoolExecutor

    warmup_rules = rules or {}
    pairs = [(fp, _detect_language(fp)) for fp in files]
    cache_db: str | None = str(db_path) if use_cache and store is not None else None
    # 与串行路径 _check_with_cache 保持一致: 缓存键必须包含 semantic / run_linters,
    # 否则 jobs>1 + use_cache=True 时仍会复用另一组标志跑出的结果。
    worker_rules_hash = f"{rules_hash}:s{int(semantic)}:l{int(run_linters)}"
    results: list[CheckResult] = []
    degraded = 0
    hits = 0
    misses = 0
    cache_enabled = cache_db is not None
    # 延迟导入 worker 模块: worker 需要 checker.check_file, 而 checker 在模块级
    # 导入 worker 就成环 (checker → _checker_workers → checker)。
    # 改为在真正要开进程池时再导入, 依赖方向单一。
    from ._checker_workers import _worker_check, _worker_init

    # 合并进同一个 with: prime 必须发生在进程池创建之前 (worker 经 fork 继承该表,
    # 子进程内不再 spawn)。非 fork 启动方式下 worker 拿不到表, 自动回退逐文件 spawn。
    # 这里用 ExitStack 而不是括号化 with (PEP 3.10+): parso 0.8.7 (mutmut 2.x 的
    # 依赖) 无法解析 `with (a, b as c):`, 变异测试会在解析阶段直接失败。
    with contextlib.ExitStack() as stack:
        stack.enter_context(_batched_linters(files, run_linters))
        executor = stack.enter_context(
            ProcessPoolExecutor(max_workers=jobs, initializer=_worker_init, initargs=(warmup_rules, cache_db))
        )
        worker_results: Iterator[tuple[CheckResult | None, int, bool | None]] = executor.map(
            _worker_check,
            pairs,
            [semantic] * len(pairs),
            [run_linters] * len(pairs),
            [cache_db] * len(pairs),
            [worker_rules_hash] * len(pairs),
            chunksize=16,
        )
        for worker_result in worker_results:
            try:
                if worker_result is None:
                    # 向后兼容：异常/旧协议意外返回 None
                    degraded += 1
                    misses += 1 if cache_enabled else 0
                    continue
                result, was_degraded, cache_hit = worker_result
                degraded += int(was_degraded or 0)
                if result is not None:
                    results.append(result)
                if cache_hit is True:
                    hits += 1
                elif cache_hit is False:
                    misses += 1
            except Exception as exc:  # noqa: BLE001 -- worker 结果处理为并行边界，失败记 debug 并计降级继续
                logger.debug(f"worker 结果处理失败: {exc}")
                degraded += 1
    return results, degraded, {"cache_hits": hits, "cache_misses": misses}
