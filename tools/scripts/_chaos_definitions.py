"""chaos 实验定义域混入（拆分自 chaos_experiment_runner，AST 逐字搬移）。

10 个 ``_create_*_experiment`` 构造器原样迁入本混入类；门面组合类经多
继承获得，``__module__`` 仍为门面。
"""

from __future__ import annotations

from typing import Any


class _ChaosDefinitionsMixin:
    """实验 CR 构造器域（混入门面 ChaosExperimentRunner）。"""

    def _create_pod_kill_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "PodChaos",
            "metadata": {
                "name": "pod-kill-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "action": "pod-failure",
                "mode": config.get("mode", "one"),
                "selector": config.get("selector", {"namespaces": ["staging"]}),
                "duration": config.get("duration", "30s"),
            },
        }

    def _create_network_latency_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "NetworkChaos",
            "metadata": {
                "name": "network-latency-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "action": "delay",
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "delay": {
                    "latency": config.get("latency", "200ms"),
                    "correlation": config.get("correlation", "25"),
                    "jitter": config.get("jitter", "50ms"),
                },
                "duration": config.get("duration", "5m"),
            },
        }

    def _create_network_loss_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "NetworkChaos",
            "metadata": {
                "name": "network-loss-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "action": "loss",
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "loss": {
                    "loss": config.get("loss", "10%"),
                    "correlation": config.get("correlation", "25"),
                },
                "duration": config.get("duration", "3m"),
            },
        }

    def _create_cpu_stress_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "StressChaos",
            "metadata": {
                "name": "cpu-stress-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "stressors": {
                    "cpu": {
                        "workers": config.get("workers", 2),
                        "load": config.get("load", 80),
                    },
                },
                "duration": config.get("duration", "5m"),
            },
        }

    def _create_memory_stress_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "StressChaos",
            "metadata": {
                "name": "memory-stress-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "stressors": {
                    "memory": {
                        "workers": config.get("workers", 1),
                        "size": config.get("size", "512MB"),
                    },
                },
                "duration": config.get("duration", "3m"),
            },
        }

    def _create_disk_fill_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "DiskChaos",
            "metadata": {
                "name": "disk-fill-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "action": "fill",
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "fill": {
                    "size": config.get("size", "80%"),
                },
                "duration": config.get("duration", "2m"),
            },
        }

    def _create_dns_failure_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "DNSChaos",
            "metadata": {
                "name": "dns-failure-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "dnsServer": "8.8.8.8",
                "patterns": [config.get("domain", "external-api.example.com")],
                "duration": config.get("duration", "2m"),
            },
        }

    def _create_time_chaos_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "TimeChaos",
            "metadata": {
                "name": "time-chaos-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "timeOffset": config.get("offset", "10s"),
                "duration": config.get("duration", "1m"),
            },
        }

    def _create_io_chaos_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "IOChaos",
            "metadata": {
                "name": "io-chaos-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "action": "latency",
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "delay": config.get("latency", "100ms"),
                "errors": config.get("error_rate", "5%"),
                "duration": config.get("duration", "2m"),
            },
        }

    def _create_kernel_chaos_experiment(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "apiVersion": "chaos-mesh.org/v1alpha1",
            "kind": "KernelChaos",
            "metadata": {
                "name": "kernel-chaos-experiment",
                "namespace": "chaos-mesh",
            },
            "spec": {
                "mode": "all",
                "selector": {"namespaces": ["staging"]},
                "failKernRequest": config.get("fail_type", "page_fault"),
                "duration": config.get("duration", "30s"),
            },
        }
