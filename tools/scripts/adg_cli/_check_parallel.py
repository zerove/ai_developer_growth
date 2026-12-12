"""并行与目录入口域真源（check.py 拆分）：目录检查、串行/并行分派与 worker。

由门面 check.py 再导出全部符号；``check_file`` 调用点经门面解析
（ADR-103），以保住测试对门面 ``check_file`` 属性的替换面
（test_check_error_propagation 经 fork 继承门面替换后在 worker 内生效）。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts.adg_cli._cache import (
    FileCheckCache,
    init_worker_cache,
    worker_cache,
)
from tools.scripts.adg_cli._check_collect import _collect_files
from tools.scripts.adg_cli._check_per_file import check_file as check_file
from tools.scripts.adg_cli.core import (
    Issue,
)
from tools.scripts.app_config import get_setting

if TYPE_CHECKING:
    pass


def _facade() -> Any:
    """解析门面模块（ADR-103 解析器模式）：经门面读取被替换属性。"""
    facade = sys.modules.get("tools.scripts.adg_cli.check")
    if facade is not None:
        return facade
    return sys.modules[__name__]


def check_directory(
    dirpath: Path,
    rules: dict[str, Any],
    severity_filter: str | None = None,
    jobs: int | None = None,
) -> list[Issue]:
    """Check all code files in a directory (V2.21 P5-35 拆分: 抽 _collect_files + _run_checks).

    Args:
        dirpath: Directory to check
        rules: Rules to apply
        severity_filter: Filter by severity level
        jobs: Number of parallel jobs (None/<=0 = use configured default from [tool.adg] jobs, default 4)
    """
    files_to_check = _collect_files(dirpath)
    effective_jobs = jobs if jobs and jobs > 0 else int(str(get_setting("jobs", default=4) or 4))
    return _run_checks(files_to_check, rules, severity_filter, effective_jobs)


def _run_checks(files: list[Path], rules: dict[str, Any], severity_filter: str | None, jobs: int) -> list[Issue]:
    """运行检查 (parallel or sequential, 模块级 helper).

    Args:
        files: 待检查文件列表
        rules: 规则
        severity_filter: 严重度过滤
        jobs: 并行数 (1 = sequential)

    Returns:
        全部 issue 列表。**单个文件检查失败也算 issue**（`check-error`），
        以保证并行与串行对同一输入给出相同的退出码（ADR-078）。
    """
    if jobs > 1 and len(files) > 1:
        return _check_files_parallel(files, rules, severity_filter, jobs)
    all_issues: list[Issue] = []
    for filepath in files:
        try:
            all_issues.extend(_facade().check_file(filepath, rules, severity_filter))
        except Exception as exc:  # noqa: BLE001 - 崩溃必须留痕, 不得静默跳过
            all_issues.append(_make_check_error_issue(filepath, exc))
    return all_issues


def _make_check_error_issue(filepath: Path, exc: BaseException) -> Issue:
    """把“文件检查失败”本身变成一条 error 级 Issue (ADR-078).

    不这样做的话：worker 崩溃的文件会被静默剔除，调用方拿到的 issue
    列表与“该文件干净”**无法区分**，于是 `adg check` 对一个实际未检查的
    文件返回退出码 0（fail-open）。把崩溃升格为 error 后，退出码必然
    非零，且崩溃文件在输出里可见。
    """
    return Issue(
        rule_id="check-error",
        severity="error",
        category="infrastructure",
        file=str(filepath),
        line=1,
        column=1,
        message=f"检查失败，该文件未被检查: {type(exc).__name__}: {exc}",
        fix_hint="检查该文件是否可读、是否被其他进程占用，或用 --jobs 1 重试",
    )


def _check_file_cached_worker(
    filepath: Path, rules: dict[str, Any], severity_filter: str | None
) -> tuple[list[Issue], bool, int]:
    """worker 侧带缓存的单文件检查（模块级函数，可被 pickle）。

    返回 `(issues, cache_hit, degraded)`；未启用缓存时 cache_hit 恒为 False。
    """
    cache = worker_cache()
    if cache is None:
        return _facade().check_file(filepath, rules, severity_filter), False, 0
    before = cache.degraded
    issues, cache_hit = cache.check_file(filepath, rules, severity_filter, _facade().check_file)
    return issues, cache_hit, cache.degraded - before


def _check_files_parallel(
    files: list[Path],
    rules: dict[str, Any],
    severity_filter: str | None,
    jobs: int,
    cache: FileCheckCache | None = None,
) -> list[Issue]:
    """Check files in parallel using ProcessPoolExecutor.

    worker 抛异常时**不静默剔除**该文件，而是生成一条 `check-error`
    error 级 Issue（ADR-078），确保调用方能区分“干净”与“没检查到”。
    """
    import os
    from concurrent.futures import ProcessPoolExecutor, as_completed

    if not files:
        return []

    all_issues: list[Issue] = []

    # Limit jobs to CPU count or file count
    max_workers = min(jobs, len(files), os.cpu_count() or 4)

    cache_db = cache.db_path if cache is not None else None
    cache_signature = cache.signature if cache is not None else ""

    with ProcessPoolExecutor(
        max_workers=max_workers,
        initializer=init_worker_cache,
        initargs=(cache_db, cache_signature),
    ) as executor:
        # Submit all files for checking
        future_to_file = {
            executor.submit(_check_file_cached_worker, filepath, rules, severity_filter): filepath for filepath in files
        }

        # Collect results as they complete
        for future in as_completed(future_to_file):
            filepath = future_to_file[future]
            try:
                issues, cache_hit, degraded = future.result()
                if cache is not None:
                    if cache_hit:
                        cache.hits += 1
                    else:
                        cache.misses += 1
                    cache.degraded += degraded
                all_issues.extend(issues)
            except Exception as exc:  # noqa: BLE001 - 崩溃必须留痕, 不得静默剔除
                # ADR-078: 旧实现只 print 警告, 使崩溃文件从结果中消失,
                # 导致该文件被漏检且退出码仍为 0。改为升格为 error Issue。
                all_issues.append(_make_check_error_issue(filepath, exc))
                print(
                    f"Warning: Error checking {filepath}: {exc}",
                    file=sys.stderr,
                )

    return all_issues
