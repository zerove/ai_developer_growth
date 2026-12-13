"""performance 优化器核心域混入（拆分自 performance 门面，AST 逐字搬移）。

承载 PerformanceOptimizer 核心方法（__init__/metrics/diagnostics/
optimized_check_directory/_partition_files/_run_checks_parallel_or_serial/
_build_metrics），逐字搬移自原 performance.py（方法体零改动）；仅
__init__ 内 FileCache() 跨类构造改经门面解析器按名读取门面当前
FileCache（ADR-103 模式）。执行域方法经继承 _PerformanceExecutionMixin
获得；cache 属性用类级注解直写声明（类型层，不用 TYPE_CHECKING 包裹）。
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from ._performance_cache import FileCache
from ._performance_execution import _PerformanceExecutionMixin
from ._performance_models import PerformanceMetrics
from ._performance_resolver import _resolve_attr


class _PerformanceOptimizerMixin(_PerformanceExecutionMixin):
    """优化器核心域混入：七方法（逐字搬移，跨类构造经门面解析）。"""

    cache: FileCache | None  # 类型层声明：实例由 __init__ 注入（cache_enabled 时为 FileCache）

    def __init__(self, max_workers: int | None = None, cache_enabled: bool = True) -> None:
        self.max_workers = max_workers or min(os.cpu_count() or 4, 8)
        self.cache = _resolve_attr("FileCache")() if cache_enabled else None
        # worker 失败记录: filepath -> 原因。用于识别"静默没检查到"的文件,
        # 避免与"检查通过"混淆 (ADR-074)。
        self.failed_files: dict[str, str] = {}
        self._metrics = PerformanceMetrics(
            total_files=0,
            cached_files=0,
            new_files=0,
            changed_files=0,
            scan_time_ms=0,
            cache_hit_rate=0,
            files_per_second=0,
            avg_ms_per_file=0,
            parallel_workers=self.max_workers,
            peak_memory_mb=0,
        )

    @property
    def metrics(self) -> PerformanceMetrics:
        """Get the last scan's performance metrics."""
        return self._metrics

    def diagnostics(self) -> dict[str, Any]:
        """返回 JSON 可序列化诊断信息（Phase 2.3/3 可观测性）。"""
        m = self._metrics
        return {
            "cache": {
                "enabled": self.cache is not None,
                "cached_files": m.cached_files,
                "cache_hit_rate": m.cache_hit_rate,
                "new_files": m.new_files,
            },
            "failed_files": dict(self.failed_files),
            "failed_count": len(self.failed_files),
            "total_files": m.total_files,
            "scan_time_ms": m.scan_time_ms,
        }

    def optimized_check_directory(
        self,
        dirpath: Path,
        languages: list[str] | None = None,
        incremental: bool = True,
        parallel: bool = True,
    ) -> list[dict[str, Any]]:
        """Optimized directory checking with caching and parallelism (V2.21 P5-48 拆分: 抽 _partition_files + _run_checks_parallel_or_serial + _build_metrics)."""
        start_time = time.monotonic()

        # 每次扫描前清空, 避免上一轮的失败记录污染本轮判定。
        self.failed_files = {}

        source_files = self._collect_files(dirpath, languages)
        total_files = len(source_files)

        files_to_check, cached_results, cached_count = self._partition_files(source_files, incremental)

        new_files = len(files_to_check)
        results = self._run_checks_parallel_or_serial(files_to_check, parallel)

        # Update cache
        if self.cache:
            for result in results:
                if result is not None:
                    self.cache.set(result["file"], result)
            self.cache.save()

        scan_time = (time.monotonic() - start_time) * 1000
        all_results = cached_results + [r for r in results if r is not None]
        self._metrics = self._build_metrics(total_files, cached_count, new_files, scan_time, parallel)
        return all_results

    def _partition_files(
        self, source_files: list[Path], incremental: bool
    ) -> tuple[list[tuple[str, str | None]], list[dict[str, Any]], int]:
        """分离 cached 和 uncached 文件 (方法级 helper).

        Args:
            source_files: 待扫描文件列表
            incremental: 是否使用 cache

        Returns:
            (files_to_check, cached_results, cached_count) 三元组
        """
        files_to_check: list[tuple[str, str | None]] = []
        cached_results: list[dict[str, Any]] = []
        cached_count = 0
        if incremental and self.cache:
            for filepath in source_files:
                str_path = str(filepath)
                cached = self.cache.get(str_path)
                if cached is not None:
                    cached_results.append(cached)
                    cached_count += 1
                else:
                    language = self._detect_language(filepath)
                    files_to_check.append((str_path, language))
        else:
            for filepath in source_files:
                str_path = str(filepath)
                language = self._detect_language(filepath)
                files_to_check.append((str_path, language))
        return files_to_check, cached_results, cached_count

    def _run_checks_parallel_or_serial(
        self, files_to_check: list[tuple[str, str | None]], parallel: bool
    ) -> list[dict[str, Any] | None]:
        """根据 parallel 和 new_files 数量分派 parallel or serial 检查 (方法级 helper).

        Args:
            files_to_check: 待检查文件
            parallel: 是否并行

        Returns:
            检查结果列表
        """
        if parallel and len(files_to_check) > 4:
            return self._parallel_check(files_to_check)
        return self._serial_check(files_to_check)

    def _build_metrics(
        self,
        total_files: int,
        cached_count: int,
        new_files: int,
        scan_time: float,
        parallel: bool,
    ) -> PerformanceMetrics:
        """构造 PerformanceMetrics (方法级 helper).

        Args:
            total_files: 总文件数
            cached_count: 命中缓存数
            new_files: 新文件数
            scan_time: 扫描时间 ms
            parallel: 是否并行

        Returns:
            PerformanceMetrics 实例
        """
        return PerformanceMetrics(
            total_files=total_files,
            cached_files=cached_count,
            new_files=new_files,
            changed_files=new_files - cached_count if total_files > 0 else 0,
            scan_time_ms=scan_time,
            cache_hit_rate=cached_count / total_files if total_files > 0 else 0,
            files_per_second=total_files / (scan_time / 1000) if scan_time > 0 else 0,
            avg_ms_per_file=scan_time / total_files if total_files > 0 else 0,
            parallel_workers=self.max_workers if parallel else 1,
            peak_memory_mb=self._get_memory_usage(),
        )
