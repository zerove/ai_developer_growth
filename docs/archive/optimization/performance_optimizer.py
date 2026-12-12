"""
性能优化工具 - 实现Phase 2的推荐优化

此脚本实现以下优化:
1. 智能缓存策略 (LRU)
2. 并行处理优化
3. I/O预读取机制
"""

import argparse
import os
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from typing import Any

try:  # 直接脚本
    from _benchmark_suite import BenchmarkSuite as BenchmarkSuite
    from _io_manager import IOManager as IOManager
    from _performance_monitor import PerformanceMonitor as PerformanceMonitor
except ImportError:  # python -m 包上下文
    from docs.archive.optimization._benchmark_suite import BenchmarkSuite as BenchmarkSuite
    from docs.archive.optimization._io_manager import IOManager as IOManager
    from docs.archive.optimization._performance_monitor import PerformanceMonitor as PerformanceMonitor


# 智能缓存策略模块
class SmartCacheManager:
    def __init__(self, cache_dir: str = ".cache/adg", max_memory_mb: int = 512):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_memory_mb = max_memory_mb
        self.cache_stats = {"hits": 0, "misses": 0, "size_mb": 0}

        # LRU 缓存实现
        self.cache = {}
        self.access_order = []

    def get(self, key: str) -> str | None:
        """获取缓存项"""
        if key in self.cache:
            # 更新访问顺序
            self.access_order.remove(key)
            self.access_order.append(key)
            self.cache_stats["hits"] += 1
            return self.cache[key]

        self.cache_stats["misses"] += 1
        return None

    def put(self, key: str, value: str, size_kb: int = 1):
        """存储缓存项"""
        if key in self.cache:
            self.access_order.remove(key)

        # 如果缓存满了，移除最久未访问的项
        if len(self.cache) >= self._max_cache_size():
            oldest_key = self.access_order.pop(0)
            del self.cache[oldest_key]

        self.cache[key] = value
        self.access_order.append(key)
        self.cache_stats["size_mb"] = sum(len(v.encode()) for v in self.cache.values()) / (1024 * 1024)

    def _max_cache_size(self) -> int:
        """计算最大缓存项数量"""
        return int(self.max_memory_mb * 0.8)  # 使用80%内存

    def get_stats(self) -> dict:
        """获取缓存统计信息"""
        total_requests = self.cache_stats["hits"] + self.cache_stats["misses"]
        hit_rate = self.cache_stats["hits"] / total_requests * 100 if total_requests > 0 else 0

        return {
            "hits": self.cache_stats["hits"],
            "misses": self.cache_stats["misses"],
            "hit_rate_percent": round(hit_rate, 2),
            "size_mb": round(self.cache_stats["size_mb"], 2),
            "cache_size": len(self.cache),
            "max_size": self._max_cache_size(),
        }


# 并行处理优化模块
class ParallelProcessor:
    def __init__(self, max_workers: int = None, use_processes: bool = True):
        self.max_workers = max_workers or os.cpu_count() or 4
        self.use_processes = use_processes
        self.task_queue = []
        self.result_queue = []

    def process_files_batch(
        self, files: list[Path], processor_func, batch_size: int = 10, use_cache: bool = True
    ) -> list[tuple[str, Any]]:
        """批处理文件处理"""
        if len(files) <= batch_size:
            # 小批次，直接处理
            return [processor_func(f) for f in files]

        # 大批次，使用并行处理
        if self.use_processes:
            with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
                futures = []
                for i in range(0, len(files), batch_size):
                    batch = files[i : i + batch_size]
                    future = executor.submit(self._process_batch, batch, processor_func)
                    futures.append(future)

                results = []
                for future in futures:
                    results.extend(future.result())

                return results
        else:
            # 使用线程池
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = []
                for i in range(0, len(files), batch_size):
                    batch = files[i : i + batch_size]
                    future = executor.submit(self._process_batch, batch, processor_func)
                    futures.append(future)

                results = []
                for future in futures:
                    results.extend(future.result())

                return results

    def _process_batch(self, files: list[Path], processor_func) -> list[tuple[str, Any]]:
        """处理一批文件"""
        return [(str(f), processor_func(f)) for f in files]


# I/O预读取模块


# 性能监控模块


# 基准测试套件类


# 示例处理器函数
def example_file_processor(filepath: Path) -> dict:
    """示例文件处理器"""
    try:
        content = filepath.read_text(encoding="utf-8")
        lines = len(content.splitlines())
        chars = len(content)

        # 简单的分析
        return {
            "file": str(filepath),
            "lines": lines,
            "chars": chars,
            "is_python": filepath.suffix == ".py",
            "is_large_file": chars > 10000,
            "word_count": len(content.split()),
        }
    except (OSError, UnicodeDecodeError, ValueError, TypeError, AttributeError) as e:  # noqa: BLE001 -- 归档优化脚本：逐文件分析边界，失败转 error dict
        return {"file": str(filepath), "error": str(e)}


def main():
    """主函数 - 执行所有性能优化"""
    parser = argparse.ArgumentParser(description="性能优化工具")
    parser.add_argument("--mode", choices=["cache", "parallel", "io", "all"], default="all", help="优化模式")
    parser.add_argument("--workers", type=int, help="并行工作线程数")
    parser.add_argument("--cache-size", type=int, help="缓存大小 (MB)")
    parser.add_argument("--preload-size", type=int, help="预读取大小")
    parser.add_argument("--test", action="store_true", help="运行性能测试")
    parser.add_argument("--benchmark", action="store_true", help="运行基准测试对比")

    args = parser.parse_args()

    print("⚡ 开始性能优化...")

    if args.mode in ["cache", "all"]:
        print("\n📋 步骤1: 智能缓存策略")
        cache_manager = SmartCacheManager(cache_dir=".cache/adg", max_memory_mb=args.cache_size or 512)

        # 示例缓存操作
        cache_manager.put("test1", "这是测试数据1", 2)
        cache_manager.put("test2", "这是测试数据2", 2)
        cache_manager.put("test3", "这是测试数据3", 2)

        # 模拟一些访问
        for _ in range(5):
            cache_manager.get("test1")

        for _ in range(2):
            cache_manager.get("test2")

        for _ in range(3):
            cache_manager.get("nonexistent")

        print("📊 缓存统计:")
        stats = cache_manager.get_stats()
        for key, value in stats.items():
            print(f"   📈 {key}: {value}")

    if args.mode in ["parallel", "all"]:
        print("\n📋 步骤2: 并行处理优化")
        processor = ParallelProcessor(max_workers=args.workers, use_processes=(args.mode == "all"))

        # 创建测试文件
        test_files = []
        for i in range(20):
            test_file = Path(f"scripts/test/test_file_{i}.py")
            test_file.parent.mkdir(parents=True, exist_ok=True)
            test_file.write_text(f"# 测试文件 {i}\n" * 100)
            test_files.append(test_file)

        # 批处理处理
        results = processor.process_files_batch(test_files, example_file_processor, batch_size=5)

        print(f"📊 处理了 {len(results)} 个文件")
        successful = len([r for r in results if "error" not in r[1]])
        print(f"✅ 成功处理: {successful} 个文件")

        # 清理测试文件
        for test_file in test_files:
            test_file.unlink()
        Path("scripts/test").rmdir()

    if args.mode in ["io", "all"]:
        print("\n📋 步骤3: I/O预读取优化")
        io_manager = IOManager(preload_size=args.preload_size or 100)

        # 创建测试文件
        test_files = []
        for i in range(10):
            test_file = Path(f"scripts/io_test_{i}.txt")
            test_file.write_text(f"I/O测试文件 {i}\n" * 1000)
            test_files.append(test_file)

        # 测试预读取
        print("🔄 测试预读取功能:")
        for i, test_file in enumerate(test_files):
            content = io_manager.get_file_with_cache(test_file)
            line_count = len(content.splitlines()) if content else 0
            print(f"   📄 文件 {i}: {line_count} 行")

        # 清空缓存
        io_manager.clear_cache()

        # 清理测试文件
        for test_file in test_files:
            test_file.unlink()

    if args.test:
        print("\n📋 步骤4: 性能测试")
        monitor = PerformanceMonitor()

        # 模拟一些操作
        for i in range(5):
            monitor.start_timer("file_processing")
            time.sleep(0.01)  # 模拟处理时间
            monitor.end_timer("file_processing")

        monitor.print_summary()

    if args.benchmark:
        print("\n📋 步骤4: 基准测试对比")
        benchmark = BenchmarkSuite()
        benchmark.bench_file_processing(files_count=20, batch_size=10)
        benchmark.bench_caching(capacity_mb=512)
        benchmark.bench_parallelism(workers=8)
        benchmark.print_summary()

    print("\n✅ 性能优化完成！")


if __name__ == "__main__":
    main()
