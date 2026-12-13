# mypy: disable-error-code="attr-defined,no-untyped-call"
"""chaos 执行域混入（拆分自 chaos_experiment_runner，AST 逐字搬移）。

``__init__``/``run_experiment``/``run_scheduled_experiments`` 原样迁入；
仅 ``config``/``client``/``time`` 调用点改为经门面解析
（``_chaos_resolver._resolve_attr``），使字符串 patch 门面
``config.load_incluster_config`` 等在真实路径生效。
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import yaml

from tools.scripts._chaos_constants import EXPERIMENT_CONFIGS
from tools.scripts._chaos_resolver import _resolve_attr


class _ChaosExecutionMixin:
    """构造/run/调度域（混入门面 ChaosExperimentRunner）。"""

    def __init__(self, namespace: str = "default", dry_run: bool = False):
        self.namespace = namespace
        self.dry_run = dry_run

        # 初始化 Kubernetes 客户端
        try:
            _resolve_attr("config").load_incluster_config()
        except _resolve_attr("config").ConfigException:
            _resolve_attr("config").load_kube_config()

        self.custom_api = _resolve_attr("client").CustomObjectsApi()
        self.core_api = _resolve_attr("client").CoreV1Api()
        self.apps_api = _resolve_attr("client").AppsV1Api()

        # 实验定义与配置 (见模块级常量)
        self.experiments = {name: getattr(self, f"_create_{name.lower()}_experiment") for name in EXPERIMENT_CONFIGS}
        self.experiment_configs: dict[str, dict[str, Any]] = {k: dict(v) for k, v in EXPERIMENT_CONFIGS.items()}

    def run_experiment(
        self, experiment_name: str, target_namespace: str | None = None, custom_config: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """运行指定的混沌实验"""
        if experiment_name not in self.experiments:
            raise ValueError(f"未知实验: {experiment_name}. 可用实验: {list(self.experiments.keys())}")

        ns = target_namespace or self.namespace
        config: dict[str, Any] = self.experiment_configs.get(experiment_name, {}).copy()
        if custom_config:
            config.update(custom_config)

        print(f"开始实验: {experiment_name}")
        print(f"命名空间: {ns}")
        print(f"配置: {json.dumps(config, indent=2)}")

        # 创建实验 CR
        experiment_yaml = self.experiments[experiment_name](config)

        if self.dry_run:
            print("=== DRY RUN 模式，仅输出 YAML ===")
            print(yaml.dump(experiment_yaml))
            return {"status": "dry_run", "experiment": experiment_name, "yaml": experiment_yaml}

        # 创建并监控、清理
        self._apply_experiment(experiment_name, experiment_yaml)
        result = self._monitor_experiment(experiment_name, config.get("duration", "5m"))
        self._cleanup_experiment(experiment_name)

        return result

    def run_scheduled_experiments(self, experiments: list[str] | None = None) -> dict[str, Any]:
        """运行预定的实验套件"""
        if experiments is None:
            experiments = [
                "POD_KILL",
                "NETWORK_LATENCY",
                "NETWORK_LOSS",
                "CPU_STRESS",
                "MEMORY_STRESS",
            ]

        results = {}
        for exp in experiments:
            print(f"\n{'=' * 50}")
            print(f"执行实验: {exp}")
            print(f"{'=' * 50}")

            try:
                result = self.run_experiment(exp)
                results[exp] = result
                print(f"✅ {exp} 完成")
            except Exception as e:  # noqa: BLE001 -- 混沌实验为外部边界，单实验失败记入 results 继续
                print(f"❌ {exp} 失败: {e}")
                results[exp] = {"error": str(e)}

            # 实验间隔
            _resolve_attr("time").sleep(30)

        return {"experiments": results, "timestamp": datetime.now().isoformat()}
