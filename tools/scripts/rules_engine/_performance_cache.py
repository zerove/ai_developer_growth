"""performance 文件缓存（拆分自 performance 门面，AST 逐字搬移）。

承载 FileCache 整类，逐字搬移自原 performance.py（方法体零改动）；
CacheEntry 经数据模型子模块导入，file_hash_full 等原导入名直引本域
所需子集。跨类对象同一性由门面再导出保证（门面 FileCache 与本类同
一对象，测试对 _check_file_worker 类属性的 patch 经类对象实时读取）。
"""

from __future__ import annotations

import os
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

from tools.scripts._common import file_hash_full

from ._performance_models import CacheEntry


class FileCache:
    """LRU cache for file analysis results."""

    def __init__(self, max_entries: int = 10000, cache_dir: Path | None = None) -> None:
        self.max_entries = max_entries
        self.cache_dir = cache_dir or Path.home() / ".cache" / "adg" / "analysis"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._memory_cache: dict[str, CacheEntry] = {}
        self._load_disk_cache()

    def _load_disk_cache(self) -> None:
        """Load cache entries from disk."""
        cache_index = self.cache_dir / "index.txt"
        if not cache_index.exists():
            return

        try:
            for line in cache_index.read_text().splitlines()[: self.max_entries]:
                parts = line.strip().split("|")
                if len(parts) == 4:
                    filepath, file_hash, timestamp, size = parts
                    cache_file = self.cache_dir / f"{file_hash}.cache"
                    if cache_file.exists():
                        import json

                        try:
                            result = json.loads(cache_file.read_text())
                            self._memory_cache[filepath] = CacheEntry(
                                file_hash=file_hash,
                                result=result,
                                timestamp=float(timestamp),
                                size=int(size),
                            )
                        except (ValueError, OSError):
                            pass  # cache entry invalid
        except (OSError, json.JSONDecodeError):
            pass  # cache load error

    def get(self, filepath: str) -> dict[str, Any] | None:
        """Get cached result for a file."""
        entry = self._memory_cache.get(filepath)
        if entry is None:
            return None

        # Check if file has changed
        try:
            os.stat(filepath)
            current_hash = file_hash_full(Path(filepath))
            if current_hash != entry.file_hash:
                del self._memory_cache[filepath]
                return None
        except OSError:
            return None

        return entry.result

    def set(self, filepath: str, result: dict[str, Any]) -> None:
        """Cache a result for a file."""
        try:
            stat = os.stat(filepath)
            file_hash = file_hash_full(Path(filepath))
            entry = CacheEntry(
                file_hash=file_hash,
                result=result,
                timestamp=time.time(),
                size=stat.st_size,
            )
            self._memory_cache[filepath] = entry

            # Evict if over limit
            if len(self._memory_cache) > self.max_entries:
                oldest_key = min(self._memory_cache, key=lambda k: self._memory_cache[k].timestamp)
                del self._memory_cache[oldest_key]
        except OSError:
            pass  # stat failed

    def save(self) -> None:
        """Persist cache to disk."""
        import json

        cache_index = self.cache_dir / "index.txt"
        lines: list[str] = []

        for filepath, entry in self._memory_cache.items():
            lines.append(f"{filepath}|{entry.file_hash}|{entry.timestamp}|{entry.size}")

            cache_file = self.cache_dir / f"{entry.file_hash}.cache"
            with suppress(OSError, TypeError):  # write cache failed
                cache_file.write_text(json.dumps(entry.result))

        with suppress(OSError):  # cache write failed
            cache_index.write_text("\n".join(lines[: self.max_entries]))

    def clear(self) -> None:
        """Clear the cache."""
        self._memory_cache.clear()
        import shutil

        if self.cache_dir.exists():
            shutil.rmtree(self.cache_dir)
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        total_size = sum(e.size for e in self._memory_cache.values())
        return {
            "entries": len(self._memory_cache),
            "total_size_mb": total_size / (1024 * 1024),
            "max_entries": self.max_entries,
        }

    @staticmethod
    def _check_file_worker(args: tuple[str, str | None]) -> dict[str, Any] | None:
        """Worker function for parallel file checking.

        注意: 下面 ``except (AttributeError, OSError) -> None`` 是一个
        **fail-open** 分支 (失败被吐成 None, 父进程只会把它剔除)。自
        ADR-074/076 起, 父进程两条路径都会把这种 None 记入
        ``failed_files``, 因此本分支**不再是静默的**。

        保留它的理由: ``return None`` 是既有返回契约的一部分, 上层
        ``optimized_check_directory`` 依赖 ``None`` 过滤。彻底删掉会
        改变行为而非修复问题。

        已逐条证伪的触发源 (勿重复排查, 详见 CONTEXT.md):
        fork 后惰性 import 触发 AttributeError、外部 ruff 子进程失败、
        生成规则目录读取、共享配置被删导致的 FileNotFoundError、
        fd 耗尽 (EMFILE) —— 五项实测均无法让本分支触发。
        """
        filepath, language = args
        try:
            from pathlib import Path

            from tools.scripts.rules_engine.checker import check_file

            result = check_file(Path(filepath), language=language)
            return {
                "file": filepath,
                "issues": [{"rule_id": i.rule_id, "severity": i.severity, "message": i.message} for i in result.issues],
                "language": result.language,
                "skipped": result.skipped,
            }
        except (AttributeError, OSError):
            return None
