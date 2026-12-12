"""质量门禁引擎门禁规则混入（ADR-108 拆分自 quality_gate.py）。

_quality_gate_engine_gates 承 QualityGateEngine 的门禁判定类方法，
方法体逐字搬移、类内原相对序不变；经 _quality_gate_engine 组合为
QualityGateEngine。本混入内 self. 互调均在本混入内闭环，无跨混入调用。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts._quality_gate_models import GateResult
from tools.scripts.config import QualityGateConfig, SeverityLevel
from tools.scripts.rules_engine.models import CheckResult, Severity


class _EngineGatesMixin:
    """门禁判定域：零新增/上限/覆盖率/当前问题等门禁规则与辅助读取。"""

    def _gate_zero_new_errors(
        self,
        gate_name: str,
        gate_config: QualityGateConfig,
        baseline_comparison: dict[str, Any] | None,
    ) -> GateResult | None:
        """Gate 1: 零新增错误. 关闭时返回 None.

        V2.20 P4-2 拆分: 从 _filter_new_by_severity 抽取 list comprehension,
        主函数仅负责开关检查 + GateResult 构造.
        """
        if not gate_config.require_zero_new_errors:
            return None
        new_errors = self._filter_new_by_severity(baseline_comparison, "error")
        return GateResult(
            gate_name=gate_name,
            passed=len(new_errors) == 0,
            rule_id="gate.zero-new-errors",
            message=f"新增错误: {len(new_errors)} 个" if new_errors else "无新增错误",
            details={"new_errors": new_errors},
            severity=SeverityLevel.ERROR,
        )

    def _gate_zero_new_warnings(
        self,
        gate_name: str,
        gate_config: QualityGateConfig,
        baseline_comparison: dict[str, Any] | None,
    ) -> GateResult | None:
        """Gate 2: 零新增警告. 关闭时返回 None."""
        if not gate_config.require_zero_new_warnings:
            return None
        new_warnings = self._filter_new_by_severity(baseline_comparison, "warning")
        return GateResult(
            gate_name=gate_name,
            passed=len(new_warnings) == 0,
            rule_id="gate.zero-new-warnings",
            message=f"新增警告: {len(new_warnings)} 个" if new_warnings else "无新增警告",
            details={"new_warnings": new_warnings},
            severity=SeverityLevel.WARNING,
        )

    def _filter_new_by_severity(
        self,
        baseline_comparison: dict[str, Any] | None,
        severity: str,
    ) -> list[dict[str, Any]]:
        """从 baseline_comparison['new'] 过滤出指定 severity 的项.

        Args:
            baseline_comparison: 基线对比结果 (None 时返空 list)
            severity: 严重性字符串 ('error' / 'warning')

        Returns:
            匹配项列表
        """
        if not baseline_comparison:
            return []
        return [i for i in baseline_comparison.get("new", []) if i.get("severity") == severity]

    def _gate_max_new_errors(
        self,
        gate_name: str,
        gate_config: QualityGateConfig,
        baseline_comparison: dict[str, Any] | None,
    ) -> GateResult | None:
        """Gate 3: 最大新增错误数. 关闭时返回 None."""
        if gate_config.max_new_errors <= 0:
            return None
        new_errors = (
            [i for i in baseline_comparison.get("new", []) if i.get("severity") == "error"]
            if baseline_comparison
            else []
        )
        return GateResult(
            gate_name=gate_name,
            passed=len(new_errors) <= gate_config.max_new_errors,
            rule_id="gate.max-new-errors",
            message=f"新增错误数 {len(new_errors)} <= {gate_config.max_new_errors}",
            details={"count": len(new_errors), "limit": gate_config.max_new_errors},
            severity=SeverityLevel.ERROR,
        )

    def _gate_max_new_warnings(
        self,
        gate_name: str,
        gate_config: QualityGateConfig,
        baseline_comparison: dict[str, Any] | None,
    ) -> GateResult | None:
        """Gate 4: 最大新增警告数. 关闭时返回 None."""
        if gate_config.max_new_warnings <= 0:
            return None
        new_warnings = (
            [i for i in baseline_comparison.get("new", []) if i.get("severity") == "warning"]
            if baseline_comparison
            else []
        )
        return GateResult(
            gate_name=gate_name,
            passed=len(new_warnings) <= gate_config.max_new_warnings,
            rule_id="gate.max-new-warnings",
            message=f"新增警告数 {len(new_warnings)} <= {gate_config.max_new_warnings}",
            details={"count": len(new_warnings), "limit": gate_config.max_new_warnings},
            severity=SeverityLevel.WARNING,
        )

    def _gate_min_coverage(
        self,
        gate_name: str,
        gate_config: QualityGateConfig,
    ) -> GateResult | None:
        """Gate 5: 最小覆盖率. 关闭时返回 None."""
        if gate_config.min_coverage_overall <= 0:
            return None
        coverage_pct = self._read_coverage_percent()
        if coverage_pct is None:
            return GateResult(
                gate_name=gate_name,
                passed=False,
                rule_id="gate.coverage-overall",
                message="覆盖率数据不可用 (coverage.xml / .coverage 缺失)",
                details={},
                severity=SeverityLevel.ERROR,
            )
        passed = coverage_pct >= gate_config.min_coverage_overall
        return GateResult(
            gate_name=gate_name,
            passed=passed,
            rule_id="gate.coverage-overall",
            message=(
                f"整体覆盖率 {coverage_pct:.1f}% {'满足' if passed else '低于'} {gate_config.min_coverage_overall}%"
            ),
            details={
                "coverage_percent": coverage_pct,
                "min_coverage_overall": gate_config.min_coverage_overall,
            },
            severity=SeverityLevel.ERROR if not passed else SeverityLevel.WARNING,
        )

    def _read_coverage_percent(self) -> float | None:
        """读取项目整体覆盖率百分比 (0-100), 不可用时返回 None.

        优先解析 coverage.xml 的 line-rate 属性, 兜底读取 .coverage 数据文件
        (coverage.py CoverageData). 两种来源均不可用时返回 None.
        """
        import xml.etree.ElementTree as ET

        coverage_xml = Path("coverage.xml")
        if coverage_xml.exists():
            try:
                # nosec B314 - coverage.xml 由本仓 coverage 工具本地生成，非外部输入
                root = ET.parse(coverage_xml).getroot()  # nosec B314
                line_rate = float(root.attrib.get("line-rate", ""))
                return line_rate * 100.0
            except (ValueError, ET.ParseError, OSError):
                pass

        dot_coverage = Path(".coverage")
        if dot_coverage.exists():
            try:
                from coverage import Coverage

                cov = Coverage(data_file=str(dot_coverage))
                cov.load()
                total_stmts = 0
                total_missing = 0
                for f in cov.get_data().measured_files():
                    _, stmts, _, missing, _ = cov.analysis2(f)
                    total_stmts += len(stmts)
                    total_missing += len(missing)
                if total_stmts == 0:
                    return None
                return (total_stmts - total_missing) / total_stmts * 100.0
            except (ImportError, OSError, Exception):  # noqa: BLE001 -- 覆盖率数据读取边界，失败返 None 不阻断门禁
                return None
        return None

    def _gate_current_issues(
        self,
        gate_name: str,
        filtered_results: list[CheckResult],
    ) -> GateResult:
        """Gate 7: 当前总违规数检查 (始终运行).

        V2.20 P4-1 拆分: 从 _count_issue_severities 抽取三计数 (total/error/warning),
        主函数仅负责 GateResult 构造.
        """
        total_issues, error_count, warning_count = self._count_issue_severities(filtered_results)
        return GateResult(
            gate_name=gate_name,
            passed=error_count == 0,
            rule_id="gate.current-errors",
            message=f"当前错误: {error_count} 个, 警告: {warning_count} 个",
            details={"errors": error_count, "warnings": warning_count, "total": total_issues},
            severity=SeverityLevel.ERROR,
        )

    def _count_issue_severities(
        self,
        filtered_results: list[CheckResult],
    ) -> tuple[int, int, int]:
        """统计 filtered_results 中 total / error / warning 数量.

        Returns:
            (total_issues, error_count, warning_count)
        """
        total_issues = sum(len(r.issues) for r in filtered_results)
        error_count = sum(1 for r in filtered_results for i in r.issues if i.severity == Severity.ERROR)
        warning_count = sum(1 for r in filtered_results for i in r.issues if i.severity == Severity.WARNING)
        return total_issues, error_count, warning_count
