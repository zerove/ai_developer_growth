# mypy: disable-error-code="attr-defined,no-untyped-call"
"""chaos kube 交互域混入（拆分自 chaos_experiment_runner，AST 逐字搬移）。

``_apply_experiment``/``_monitor_experiment``/``_cleanup_experiment``/
``_parse_duration`` 原样迁入；仅 ``time`` 调用点改为经门面解析
（``_chaos_resolver._resolve_attr``），使字符串 patch
``tools.scripts.chaos_experiment_runner.time`` 在真实路径生效。
"""

from __future__ import annotations

from typing import Any

from kubernetes.client.rest import ApiException

from tools.scripts._chaos_constants import EXPERIMENT_PLURAL_MAP
from tools.scripts._chaos_resolver import _resolve_attr


class _ChaosKubeMixin:
    """kube 提交/监控/清理域（混入门面 ChaosExperimentRunner）。"""

    def _apply_experiment(self, experiment_name: str, experiment_yaml: dict[str, Any]) -> None:
        """向 Chaos Mesh 提交实验 CR; 已存在 (409) 时更新。"""
        plural = EXPERIMENT_PLURAL_MAP.get(experiment_name, "podchaos")
        try:
            self.custom_api.create_namespaced_custom_object(
                group="chaos-mesh.org",
                version="v1alpha1",
                namespace="chaos-mesh",
                plural=plural,
                body=experiment_yaml,
            )
            print(f"✅ 实验 {experiment_name} 创建成功")
        except ApiException as e:
            if e.status != 409:
                raise
            print("⚠️ 实验已存在，尝试更新...")
            self.custom_api.replace_namespaced_custom_object(
                group="chaos-mesh.org",
                version="v1alpha1",
                namespace="chaos-mesh",
                plural=plural,
                name=experiment_yaml["metadata"]["name"],
                body=experiment_yaml,
            )

    def _monitor_experiment(self, experiment_name: str, duration: str) -> dict[str, Any]:
        """监控实验执行过程"""
        # 解析持续时间
        duration_seconds = self._parse_duration(duration)

        print(f"监控实验执行 ({duration_seconds}秒)...")

        # 简化监控：定期检查 Pod 状态
        start_time = _resolve_attr("time").time()
        end_time = start_time + duration_seconds

        affected_pods = []

        while _resolve_attr("time").time() < end_time:
            _resolve_attr("time").sleep(10)

            # 检查目标命名空间的 Pod 状态
            try:
                pods = self.core_api.list_namespaced_pod("staging")
                for pod in pods.items:
                    if pod.status is not None and pod.status.phase != "Running":
                        affected_pods.append(
                            {
                                "name": pod.metadata.name if pod.metadata else "unknown",
                                "phase": pod.status.phase,
                                "reason": pod.status.reason if pod.status.reason else "unknown",
                            }
                        )
            except Exception as e:  # noqa: BLE001 -- K8s 监控检查为外部边界，失败打印后继续
                print(f"监控检查异常: {e}")

        return {
            "experiment": "completed",
            "duration_seconds": duration_seconds,
            "affected_pods_count": len(affected_pods),
            "affected_pods": affected_pods[:10],
        }

    def _cleanup_experiment(self, experiment_name: str) -> None:
        """清理实验资源"""
        plural_map = {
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

        plural = plural_map.get(experiment_name, "podchaos")

        try:
            self.custom_api.delete_namespaced_custom_object(
                group="chaos-mesh.org",
                version="v1alpha1",
                namespace="chaos-mesh",
                plural=plural,
                name=f"{experiment_name.lower().replace('_', '-')}-experiment",
            )
            print(f"✅ 实验 {experiment_name} 清理完成")
        except ApiException as e:
            if e.status != 404:
                print(f"⚠️ 清理实验失败: {e}")

    def _parse_duration(self, duration: str) -> int:
        """解析持续时间字符串为秒数；无法解析时回退 300 秒。"""
        duration = duration.lower().strip()
        try:
            if duration.endswith("s"):
                return int(duration[:-1])
            elif duration.endswith("m"):
                return int(duration[:-1]) * 60
            elif duration.endswith("h"):
                return int(duration[:-1]) * 3600
        except ValueError:
            pass
        return 300
