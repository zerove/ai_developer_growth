"""chaos 实验常量域（拆分自 chaos_experiment_runner，AST 段落逐字搬移）。"""

from __future__ import annotations

from typing import Any

# 实验名称 -> Chaos Mesh CRD 复数资源名
EXPERIMENT_PLURAL_MAP: dict[str, str] = {
    "POD_KILL": "podchaos",
    "NETWORK_LATENCY": "networkchaos",
    "NETWORK_LOSS": "networkchaos",
    "CPU_STRESS": "stresschaos",
    "MEMORY_STRESS": "stresschaos",
    "DISK_FILL": "diskchaos",
    "DNS_FAILURE": "dnsuchaos",
    "TIME_CHAOS": "timechaos",
    "IO_CHAOS": "iochaos",
    "KERNEL_CHAOS": "kernelchaos",
}

# 实验配置: 名称 -> 默认参数。对应的创建方法命名为 _create_<lower>_experiment。
EXPERIMENT_CONFIGS: dict[str, dict[str, Any]] = {
    "POD_KILL": {
        "description": "随机杀死目标命名空间下的 Pod，验证自愈能力",
        "duration": "30s",
        "mode": "one",
        "selector": {"namespaces": ["staging"]},
    },
    "NETWORK_LATENCY": {
        "description": "注入网络延迟，验证服务熔断和降级",
        "duration": "5m",
        "latency": "200ms",
        "jitter": "50ms",
        "correlation": "25",
    },
    "NETWORK_LOSS": {
        "description": "注入网络丢包，验证重试机制",
        "duration": "3m",
        "loss": "10%",
        "correlation": "25",
    },
    "CPU_STRESS": {
        "description": "CPU 压力测试，验证 HPA 扩容",
        "duration": "5m",
        "workers": 2,
        "load": 80,
    },
    "MEMORY_STRESS": {
        "description": "内存压力测试，验证 OOM 处理",
        "duration": "3m",
        "workers": 1,
        "size": "512MB",
    },
    "DISK_FILL": {
        "description": "磁盘填满测试，验证告警和清理",
        "duration": "2m",
        "size": "80%",
    },
    "DNS_FAILURE": {
        "description": "DNS 解析失败，验证重试和熔断",
        "duration": "2m",
        "domain": "external-api.example.com",
    },
    "TIME_CHAOS": {
        "description": "时钟偏移测试，验证证书和定时任务",
        "duration": "1m",
        "offset": "10s",
    },
    "IO_CHAOS": {
        "description": "IO 延迟/错误注入，验证存储层异常处理",
        "duration": "2m",
        "latency": "100ms",
        "error_rate": "5%",
    },
    "KERNEL_CHAOS": {
        "description": "内核级故障注入，验证系统级恢复",
        "duration": "30s",
        "fail_type": "page_fault",
    },
}


__all__ = ["EXPERIMENT_CONFIGS", "EXPERIMENT_PLURAL_MAP"]
