"""性能监控。"""

from __future__ import annotations

import time

import psutil


class PerformanceMonitor:
    def __init__(self):
        self.metrics = {}
        self.start_times = {}

    def start_timer(self, operation: str):
        """开始计时"""
        self.start_times[operation] = time.time()

    def end_timer(self, operation: str) -> float:
        """结束计时并返回耗时（秒）"""
        if operation not in self.start_times:
            return 0.0

        elapsed = time.time() - self.start_times[operation]
        del self.start_times[operation]

        # 记录指标
        if operation not in self.metrics:
            self.metrics[operation] = []
        self.metrics[operation].append(elapsed)

        return elapsed

    def get_average_time(self, operation: str) -> float:
        """获取平均耗时"""
        if operation not in self.metrics or len(self.metrics[operation]) == 0:
            return 0.0

        return sum(self.metrics[operation]) / len(self.metrics[operation])

    def get_all_stats(self) -> dict:
        """获取所有性能统计"""
        stats = {}
        for operation, times in self.metrics.items():
            if times:
                stats[operation] = {
                    "count": len(times),
                    "avg_time_seconds": round(sum(times) / len(times), 4),
                    "min_time_seconds": round(min(times), 4),
                    "max_time_seconds": round(max(times), 4),
                    "total_time_seconds": round(sum(times), 4),
                }

        return stats

    def print_summary(self):
        """打印性能摘要"""
        print("\n📊 性能监控摘要:")
        print("=" * 50)

        for operation, stat in self.get_all_stats().items():
            print(f"\n🔍 {operation}:")
            print(f"   📝 处理次数: {stat['count']}")
            print(f"   ⏱️ 平均耗时: {stat['avg_time_seconds']} 秒")
            print(f"   ⚡ 最短耗时: {stat['min_time_seconds']} 秒")
            print(f"   🐌 最长耗时: {stat['max_time_seconds']} 秒")
            print(f"   📈 总耗时: {stat['total_time_seconds']} 秒")

        # 系统资源信息
        print("\n💻 系统资源:")
        print(f"   💾 CPU 使用率: {psutil.cpu_percent():.1f}%")
        print(f"   🧠 内存使用率: {psutil.virtual_memory().percent:.1f}%")
        print(f"   💽 磁盘使用率: {psutil.disk_usage('.').percent:.1f}%")
