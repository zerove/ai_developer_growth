"""基准测试套件。"""

from __future__ import annotations

import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def _original_performance_optimizer():
    """返回原 performance_optimizer 模块，保留原模块 patch 路径。"""
    if "performance_optimizer" in sys.modules:
        return sys.modules["performance_optimizer"]
    name = __name__.rsplit(".", 1)[0] + ".performance_optimizer" if "." in __name__ else "performance_optimizer"
    return sys.modules[name]


def _process_benchmark_file(filepath: Path) -> dict:
    """读取基准测试文件并返回行数/字符数，或错误。"""
    try:
        content = filepath.read_text()
        return {"lines": len(content.splitlines()), "chars": len(content)}
    except (OSError, UnicodeDecodeError) as e:  # noqa: BLE001 -- 归档基准脚本：读取测试文件边界，失败转 error dict
        return {"error": str(e)}


class BenchmarkSuite:
    """基准测试比较器，用于性能对比分析"""

    def __init__(self):
        self.benchmark_results = {}
        self.iterations = 5

    def bench_file_processing(self, files_count: int = 20, batch_size: int = 10) -> dict:
        """测试文件批量处理性能"""
        import time
        from pathlib import Path

        # 创建测试文件
        test_files = []
        for i in range(files_count):
            test_file = Path(f"scripts/benchmark_test/file_{i}.py")
            test_file.parent.mkdir(parents=True, exist_ok=True)
            test_file.write_text(f"# 测试文件 {i}\n" * 50)
            test_files.append(test_file)

        # 测试处理函数
        process_func = _process_benchmark_file

        # 运行基准测试
        times = []
        for _ in range(self.iterations):
            start = time.time()
            with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as executor:
                futures = [executor.submit(process_func, f) for f in test_files]
                _ = [future.result() for future in futures]
            elapsed = time.time() - start
            times.append(elapsed)

        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)

        self.benchmark_results["file_processing"] = {
            "files_count": files_count,
            "batch_size": batch_size,
            "iterations": self.iterations,
            "avg_time": round(avg_time, 4),
            "min_time": round(min_time, 4),
            "max_time": round(max_time, 4),
            "throughput_mb_s": round(files_count / (avg_time * 1024 * 1024), 4) if avg_time > 0 else 0,
            "success_rate": 100.0,
        }

        # 清理
        for f in test_files:
            f.unlink()
        Path("scripts/benchmark_test").rmdir()

        print(f"   📊 文件处理: 平均 {avg_time:.4f}s, 最小 {min_time:.4f}s, 最大 {max_time:.4f}s")
        print(f"   📈 吞吐率: {self.benchmark_results['file_processing']['throughput_mb_s']} 文件/MB")
        return self.benchmark_results["file_processing"]

    def bench_caching(self, capacity_mb: int = 256) -> dict:
        """测试缓存性能"""
        cache = _original_performance_optimizer().SmartCacheManager(max_memory_mb=capacity_mb)

        # 创建缓存项
        test_keys = [f"cache_item_{i}" for i in range(100)]
        test_values = [f"data_payload_{i}" for i in range(100)]

        # 预热：随机访问缓存（模拟真实场景）
        random.shuffle(test_keys)
        for key in test_keys[:50]:  # 命中50个
            idx = random.randint(0, 99)
            cache.put(key, test_values[idx], size_kb=5)

        times = []
        for i in range(self.iterations):
            start = time.time()
            for key in test_keys:
                cache.get(key)
            elapsed = time.time() - start
            times.append(elapsed)

        avg_time = sum(times) / len(times)
        hit_rate = cache.get_stats()["hit_rate_percent"]

        self.benchmark_results["caching"] = {
            "capacity_mb": capacity_mb,
            "iterations": self.iterations,
            "accesses": len(test_keys),
            "hit_rate_percent": hit_rate,
            "avg_access_time_ms": round(avg_time * 1000, 4),
            "iterations_completed": self.iterations,
        }

        print(f"   📊 缓存: 平均访问 {avg_time * 1000:.2f}ms, 命中率 {hit_rate}%")
        return self.benchmark_results["caching"]

    def bench_parallelism(self, workers: int = 4) -> dict:
        """测试并行处理性能"""

        # 创建并行处理器
        processor = _original_performance_optimizer().ParallelProcessor(max_workers=workers, use_processes=False)

        # 创建任务文件
        test_files = []
        for i in range(50):
            test_file = Path(f"scripts/parallel_test/task_{i}.txt")
            test_file.parent.mkdir(parents=True, exist_ok=True)
            test_file.write_text(f"并行任务 {i}\n" * 20)
            test_files.append(test_file)

        def process_func(filepath: Path) -> dict:
            try:
                content = filepath.read_text()
                return {"result": len(content)}
            except (OSError, UnicodeDecodeError) as e:  # noqa: BLE001 -- 归档基准脚本：读取并行任务文件边界，失败转 error dict
                return {"error": str(e)}

        times = []
        for _ in range(self.iterations):
            start = time.time()
            results = processor.process_files_batch(test_files, process_func, batch_size=10)
            elapsed = time.time() - start
            times.append(elapsed)

        avg_time = sum(times) / len(times)
        successful = len([r for r in results if "error" not in r[1]])

        self.benchmark_results["parallelism"] = {
            "workers": workers,
            "iterations": self.iterations,
            "jobs": len(test_files),
            "avg_time": round(avg_time, 4),
            "success_rate": round(successful / len(test_files) * 100, 1),
            "throughput_per_sec": round(len(test_files) / avg_time, 2) if avg_time > 0 else 0,
            "last_results": successful,
        }

        # 清理
        for f in test_files:
            f.unlink()
        Path("scripts/parallel_test").rmdir()

        print(f"   📊 并行处理: 平均 {avg_time:.4f}s ({workers} 个worker)")
        print(f"   📈 吞吐率: {self.benchmark_results['parallelism']['throughput_per_sec']} 任务/秒")
        return self.benchmark_results["parallelism"]

    def print_summary(self):
        """打印所有基准测试结果"""
        print("\n📋 基准测试汇总:")
        print("=" * 50)

        for name, result in self.benchmark_results.items():
            print(f"\n🔬 {name}:")
            for key, value in result.items():
                if isinstance(value, float):
                    print(f"   📌 {key}: {value}")
                else:
                    print(f"   📌 {key}: {value}")
