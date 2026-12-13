#!/usr/bin/env python3
# mypy: disable-error-code="attr-defined,no-untyped-call"
"""
Chaos Mesh 月度演练自动化脚本

功能:
- 定义并执行标准化的混沌实验
- 自动化验证实验结果
- 生成实验报告
- 集成到 CI/CD 流水线

用法:
    python chaos_experiment_runner.py --experiment NETWORK_LATENCY --namespace staging
    python chaos_experiment_runner.py --schedule monthly --all-experiments
    python chaos_experiment_runner.py --experiment POD_KILL --dry-run
"""

from __future__ import annotations

import argparse
import json
import sys
import time as time

from kubernetes import client as client
from kubernetes import config as config
from kubernetes.client.rest import ApiException as ApiException

from tools.scripts._chaos_constants import (
    EXPERIMENT_CONFIGS as EXPERIMENT_CONFIGS,
)
from tools.scripts._chaos_constants import (
    EXPERIMENT_PLURAL_MAP as EXPERIMENT_PLURAL_MAP,
)
from tools.scripts._chaos_definitions import _ChaosDefinitionsMixin
from tools.scripts._chaos_execution import _ChaosExecutionMixin
from tools.scripts._chaos_kube import _ChaosKubeMixin


class ChaosExperimentRunner(_ChaosDefinitionsMixin, _ChaosKubeMixin, _ChaosExecutionMixin):
    """Chaos Mesh 实验运行器"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Chaos Mesh 月度演练自动化")
    parser.add_argument("--namespace", default="staging", help="目标命名空间")
    parser.add_argument("--experiment", help="指定实验名称")
    parser.add_argument("--all-experiments", action="store_true", help="运行所有预定实验")
    parser.add_argument("--dry-run", action="store_true", help="试运行模式")
    parser.add_argument("--schedule", choices=["monthly", "weekly", "daily"], help="定时运行模式")

    args = parser.parse_args()

    # 先判参数、再构造 runner: 构造 runner 会连 kube 配置, 在没有 kube 配置的
    # 环境(CI/新机器)里, 仅仅"没带参数"就应该打印提示并返回 1, 不该抛
    # ConfigException —— 参数校验不该依赖外部集群可用性。
    if args.schedule:
        print(f"定时任务模式: {args.schedule}")
        # 这里可以集成 cron 或 Kubernetes CronJob
        print("建议使用 Kubernetes CronJob 部署定时任务")
        return 0

    if not (args.experiment or args.all_experiments):
        print("请指定 --experiment 或 --all-experiments")
        return 1

    runner = ChaosExperimentRunner(
        namespace=args.namespace,
        dry_run=args.dry_run,
    )

    if args.experiment:
        result = runner.run_experiment(args.experiment)
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif args.all_experiments:
        result = runner.run_scheduled_experiments()
        print(json.dumps(result, indent=2, ensure_ascii=False))

    return 0


__all__ = [
    "EXPERIMENT_CONFIGS",
    "EXPERIMENT_PLURAL_MAP",
    "ApiException",
    "ChaosExperimentRunner",
    "client",
    "config",
    "main",
    "time",
]


if __name__ == "__main__":
    sys.exit(main())
