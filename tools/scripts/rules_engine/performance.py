"""Performance optimization module for the rules engine.

Provides incremental checking, parallel processing, caching,
and scan time optimization.

.. deprecated:: 现状说明（2026-08 核实）
    本模块当前无生产调用方：仅 perf_benchmark.py（基准工具）与
    测试引用。生产路径的增量缓存由 checker.check_directory(use_cache=True)
    + store.CheckStore 提供，并行执行也内置于 check_directory。
    本模块保留用于基准对比实验；若确认不再需要可整体移除。
    请勿在文档中声称其为生产加速组件。

Usage:
    from tools.scripts.rules_engine.performance import PerformanceOptimizer

    optimizer = PerformanceOptimizer()
    results = optimizer.optimized_check_directory(dirpath)

门面（ADR-103 模式拆分）：原 484 行单体按 AST 逐字切分为
_performance_models（CacheEntry / PerformanceMetrics 数据模型）、
_performance_cache（FileCache 整类）、_performance_optimizer
（PerformanceOptimizer 核心域混入）、_performance_execution
（PerformanceOptimizer 执行域混入）、_performance_resolver（门面
解析器真源）。PerformanceOptimizer 由两混入在本门面组合，类名与
方法集合保全、__module__ 为本门面；执行域对 ProcessPoolExecutor/
as_completed 的调用与 FileCache 跨类引用经解析器按门面当前属性，
使测试 patch 面（门面模块属性与 FileCache._check_file_worker 类
属性）经门面到达真实调用路径。本门面保留全部原顶层符号与导入名
（os/time/ProcessPoolExecutor/as_completed/suppress/dataclass/Path/
Any/_common_detect_language/file_hash_full 及四类），使
from tools.scripts.rules_engine.performance import ... 与相对导入
.performance 均可用。子模块不运行时 import 本门面，无循环导入；
无运行时空桩、无新增 Any 兜底（原文 dict[str, Any] 保留）。
"""

from __future__ import annotations

import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.scripts._common import detect_language as _common_detect_language
from tools.scripts._common import file_hash_full

from ._performance_cache import FileCache as FileCache
from ._performance_models import CacheEntry as CacheEntry
from ._performance_models import PerformanceMetrics as PerformanceMetrics
from ._performance_optimizer import _PerformanceOptimizerMixin as _PerformanceOptimizerMixin


class PerformanceOptimizer(_PerformanceOptimizerMixin):
    """Performance optimization for code analysis（门面组合，核心域 + 执行域混入）。"""


PerformanceOptimizer.__module__ = __name__
FileCache.__module__ = __name__
CacheEntry.__module__ = __name__
PerformanceMetrics.__module__ = __name__

__all__ = [
    "Any",
    "CacheEntry",
    "FileCache",
    "Path",
    "PerformanceMetrics",
    "PerformanceOptimizer",
    "ProcessPoolExecutor",
    "_common_detect_language",
    "as_completed",
    "dataclass",
    "file_hash_full",
    "os",
    "suppress",
    "time",
]
