"""performance 执行域混入（拆分自 performance 门面，AST 逐字搬移）。

承载 PerformanceOptimizer 执行域方法（_parallel_check/_serial_check/
_collect_files/_detect_language/_get_memory_usage/format_metrics），
逐字搬移自原 performance.py；仅两处 patch 面调用点改经门面解析器：
ProcessPoolExecutor/as_completed 按名读取门面当前模块属性（禁止直引
该二名，测试 monkeypatch 门面模块属性由此到达），FileCache 类对象经
解析器取得后实时读取 _check_file_worker 类属性（测试对类属性的
staticmethod 替换由此到达）。跨混入属性（max_workers/failed_files/
_metrics）用类级注解直写声明（类型层，不用 TYPE_CHECKING 包裹）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts._common import detect_language as _common_detect_language

from ._performance_models import PerformanceMetrics
from ._performance_resolver import _resolve_attr


class _PerformanceExecutionMixin:
    """优化器执行域混入：六方法（逐字搬移，executor 与 worker 经门面解析）。"""

    max_workers: int  # 类型层声明：实例由核心域 __init__ 注入
    failed_files: dict[str, str]  # 类型层声明：实例由核心域 __init__ 注入
    _metrics: PerformanceMetrics  # 类型层声明：实例由核心域 __init__/_build_metrics 注入

    def _parallel_check(self, files: list[tuple[str, str | None]]) -> list[dict[str, Any] | None]:
        """Run checks in parallel using ProcessPoolExecutor.

        worker 失败时**不静默丢弃**: 保留 None 占位 (维持既有返回契约,
        ``optimized_check_directory`` 仍会过滤), 但同时把失败原因记入
        ``self.failed_files``, 使调用方能区分"检查通过"与"没检查到"。

        ADR-076: 必须覆盖 worker **正常返回 None** 的情形。原先只处理了
        "抛异常" 分支, 而 ``_check_file_worker`` 内部会把
        ``AttributeError`` / ``OSError`` 吞掉后返回 None —— 那是更常见的
        失败形态, 却是静默的。实测对比:
            并行: 结果数 4, failed_files 为空   ← 无任何线索
            串行: 结果数 4, failed_files 有记录
        即 ADR-074 只修了一半, 与串行路径行为不一致。
        """
        results: list[dict[str, Any] | None] = []

        with _resolve_attr("ProcessPoolExecutor")(max_workers=self.max_workers) as executor:
            future_to_file = {executor.submit(_resolve_attr("FileCache")._check_file_worker, f): f[0] for f in files}
            for future in _resolve_attr("as_completed")(future_to_file):
                filepath = future_to_file[future]
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001 — 必须捕获, 否则整批丢失
                    # 关键: 不再把失败伪装成 None 后无声消失。None 占位仍在,
                    # 但失败原因与文件路径被记录, 调用方可据此判定 fail-open。
                    self.failed_files[filepath] = f"{type(exc).__name__}: {exc}"
                    results.append(None)
                    continue

                # ADR-076: 返回 None 与抛异常同样是"没检查到", 同样要留痕。
                # 否则该文件被上层静默剔除, 而 failed_files 空着 —— 调用方
                # 只看到结果数变少, 无从判断是漏收还是失败。
                if result is None:
                    self.failed_files[filepath] = "worker returned None (check_file raised or file unreadable)"
                results.append(result)

        return results

    def _serial_check(self, files: list[tuple[str, str | None]]) -> list[dict[str, Any] | None]:
        """Run checks serially."""
        results: list[dict[str, Any] | None] = []
        for filepath, language in files:
            result = _resolve_attr("FileCache")._check_file_worker((filepath, language))
            if result is None:
                # worker 内部已吞掉 AttributeError/OSError (见 _check_file_worker),
                # 这里补记, 否则串行路径与并行路径一样会静默少结果。
                self.failed_files[filepath] = "worker returned None (check_file raised or file unreadable)"
            results.append(result)
        return results

    def _collect_files(self, dirpath: Path, languages: list[str] | None) -> list[Path]:
        """Collect source files for checking."""
        extensions = {
            "python": {".py"},
            "javascript": {".js", ".jsx"},
            "typescript": {".ts", ".tsx"},
            "rust": {".rs"},
            "go": {".go"},
            "java": {".java"},
        }

        if languages:
            exts: set[str] = set()
            for lang in languages:
                exts.update(extensions.get(lang, set()))
        else:
            exts = set()
            for ext_set in extensions.values():
                exts.update(ext_set)

        ignore_dirs = {
            "node_modules",
            ".git",
            "__pycache__",
            ".venv",
            "venv",
            "dist",
            "build",
            ".cache",
        }

        files: list[Path] = []
        for ext in exts:
            for filepath in dirpath.rglob(f"*{ext}"):
                if any(d in filepath.parts for d in ignore_dirs):
                    continue
                files.append(filepath)

        return sorted(files)[:10000]  # Cap at 10k files

    def _detect_language(self, filepath: Path) -> str:
        """Detect language from file extension (ADR-092: 委托 _common.detect_language)."""
        return _common_detect_language(filepath) or "unknown"

    @staticmethod
    def _get_memory_usage() -> float:
        """Get current memory usage in MB."""
        try:
            import resource

            usage = resource.getrusage(resource.RUSAGE_SELF)
            return usage.ru_maxrss / 1024  # Convert to MB
        except (AttributeError, OSError):
            return 0.0

    def format_metrics(self) -> str:
        """Format performance metrics as human-readable text."""
        m = self._metrics
        lines = [
            "Performance Metrics",
            "=" * 50,
            f"Total files: {m.total_files}",
            f"Cached files: {m.cached_files} ({m.cache_hit_rate:.1%} hit rate)",
            f"New/changed files: {m.new_files}",
            f"Scan time: {m.scan_time_ms:.0f}ms",
            f"Throughput: {m.files_per_second:.1f} files/sec",
            f"Avg per file: {m.avg_ms_per_file:.1f}ms",
            f"Parallel workers: {m.parallel_workers}",
            f"Peak memory: {m.peak_memory_mb:.1f}MB",
        ]
        return "\n".join(lines)
