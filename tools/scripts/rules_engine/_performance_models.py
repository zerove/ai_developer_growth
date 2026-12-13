"""performance 数据模型（拆分自 performance 门面，AST 逐字搬移）。

承载 CacheEntry 与 PerformanceMetrics 两 dataclass，逐字搬移自原
performance.py（装饰器与字段不变）；类名/__module__ 由门面回填。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class CacheEntry:
    """Cached analysis result for a file."""

    file_hash: str
    result: dict[str, Any]
    timestamp: float
    size: int


@dataclass
class PerformanceMetrics:
    """Performance metrics for a scan."""

    total_files: int
    cached_files: int
    new_files: int
    changed_files: int
    scan_time_ms: float
    cache_hit_rate: float
    files_per_second: float
    avg_ms_per_file: float
    parallel_workers: int
    peak_memory_mb: float
