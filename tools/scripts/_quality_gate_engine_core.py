"""质量门禁引擎评估核心混入（ADR-108 拆分自 quality_gate.py）。

承 QualityGateEngine 的 __init__、evaluate、update_baseline_on_success，
方法体逐字搬移、类内原相对序不变；经 _quality_gate_engine 组合为
QualityGateEngine。跨混入的 _gate_* 互调以 TYPE_CHECKING 声明块补类型
（运行期无属性、不遮蔽真实实现，ADR-101 先例）。
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from tools.scripts._quality_gate_baseline import BaselineManager
from tools.scripts._quality_gate_exceptions import ExceptionManager
from tools.scripts._quality_gate_models import GateResult, QualityGateReport
from tools.scripts.config import GovernanceConfig, QualityGateConfig, get_config
from tools.scripts.rules_engine.models import CheckResult


class _EngineCoreMixin:
    """评估核心域：构造、evaluate 编排与成功时基线更新。"""

    if TYPE_CHECKING:

        def _gate_zero_new_errors(
            self,
            gate_name: str,
            gate_config: QualityGateConfig,
            baseline_comparison: dict[str, Any] | None,
        ) -> GateResult | None: ...

        def _gate_zero_new_warnings(
            self,
            gate_name: str,
            gate_config: QualityGateConfig,
            baseline_comparison: dict[str, Any] | None,
        ) -> GateResult | None: ...

        def _gate_max_new_errors(
            self,
            gate_name: str,
            gate_config: QualityGateConfig,
            baseline_comparison: dict[str, Any] | None,
        ) -> GateResult | None: ...

        def _gate_max_new_warnings(
            self,
            gate_name: str,
            gate_config: QualityGateConfig,
            baseline_comparison: dict[str, Any] | None,
        ) -> GateResult | None: ...

        def _gate_min_coverage(
            self,
            gate_name: str,
            gate_config: QualityGateConfig,
        ) -> GateResult | None: ...

        def _gate_current_issues(
            self,
            gate_name: str,
            filtered_results: list[CheckResult],
        ) -> GateResult: ...

    def __init__(self, config: GovernanceConfig | None = None):
        self.config = config or get_config()
        self.baseline_manager = BaselineManager(self.config.baseline)
        self.exception_manager = ExceptionManager(self.config)

    def evaluate(
        self,
        results: list[CheckResult],
        gate_name: str = "default",
        baseline: dict[str, Any] | None = None,
    ) -> QualityGateReport:
        """评估质量门禁 (orchestrator).

        V2.17 P2-2 拆分: 从 C=32 / 152 行主函数拆出 7 个 _gate_* helper.
        主函数仅负责 orchestration: 应用例外 → 基线对比 → 7 规则评估 → 汇总.
        """
        start = time.time()

        gate_config = self.config.quality_gates.get(gate_name, QualityGateConfig(name=gate_name))

        # 应用例外
        filtered_results = self.exception_manager.apply_exceptions(results)
        active_exceptions = self.exception_manager.get_active_exceptions()

        # 基线对比
        baseline_comparison = None
        if self.config.baseline.enabled:
            baseline_comparison = self.baseline_manager.compare_with_baseline(filtered_results, baseline)

        # 评估 6 项规则
        gate_results: list[GateResult] = []
        gate_evaluators: list[Callable[[], GateResult | None]] = [
            lambda: self._gate_zero_new_errors(gate_name, gate_config, baseline_comparison),
            lambda: self._gate_zero_new_warnings(gate_name, gate_config, baseline_comparison),
            lambda: self._gate_max_new_errors(gate_name, gate_config, baseline_comparison),
            lambda: self._gate_max_new_warnings(gate_name, gate_config, baseline_comparison),
            lambda: self._gate_min_coverage(gate_name, gate_config),
            lambda: self._gate_current_issues(gate_name, filtered_results),
        ]
        for gate_fn in gate_evaluators:
            result = gate_fn()
            if result is not None:
                gate_results.append(result)

        # 汇总
        all_passed = all(r.passed for r in gate_results)

        report = QualityGateReport(
            gate_name=gate_name,
            overall_passed=all_passed,
            results=gate_results,
            baseline_comparison=baseline_comparison,
            exceptions_applied=active_exceptions,
            scan_duration_ms=int((time.time() - start) * 1000),
        )

        return report

    def update_baseline_on_success(self, results: list[CheckResult]) -> None:
        """成功时更新基线"""
        if self.config.baseline.auto_update and self.config.baseline.update_on_success:
            self.baseline_manager.update_baseline(results)
