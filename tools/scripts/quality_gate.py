"""
质量门禁策略引擎（被调用的库，ADR-091）。

门禁编排唯一入口是 hooks_runner 的 quality-gate 命令；
本模块仅提供判定/报告能力（QualityGateEngine / run_quality_gate），
禁止在此新增编排入口。

核心功能:
- 基于配置的门禁规则评估
- 基线对比 (新增/已修复计数差)
- 例外管理 (申请/审批/过期)
- 多门禁模式 (PR/Release/Deploy)
- SARIF/JSON 输出
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401


from tools.scripts.config import (  # noqa: E402
    BaselineConfig,
    ExceptionRule,
    GovernanceConfig,
    QualityGateConfig,
    SeverityLevel,
    get_config,
)
from tools.scripts.hooks.baseline import _issue_key  # noqa: E402
from tools.scripts.rules_engine.models import CheckResult, Issue, Severity  # noqa: E402

logger = logging.getLogger(__name__)


@dataclass
class GateResult:
    """单个门禁检查结果"""

    gate_name: str
    passed: bool
    rule_id: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    severity: SeverityLevel = SeverityLevel.ERROR


@dataclass
class QualityGateReport:
    """质量门禁报告"""

    gate_name: str
    overall_passed: bool
    results: list[GateResult] = field(default_factory=list)
    baseline_comparison: dict[str, Any] | None = None
    exceptions_applied: list[ExceptionRule] = field(default_factory=list)
    scan_duration_ms: int = 0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate_name": self.gate_name,
            "overall_passed": self.overall_passed,
            "timestamp": self.timestamp,
            "scan_duration_ms": self.scan_duration_ms,
            "results": [
                {
                    "gate_name": r.gate_name,
                    "passed": r.passed,
                    "rule_id": r.rule_id,
                    "message": r.message,
                    "severity": r.severity.value,
                    "details": r.details,
                }
                for r in self.results
            ],
            "baseline_comparison": self.baseline_comparison,
            "exceptions_applied": [
                {
                    "id": e.id,
                    "rule": e.rule,
                    "paths": e.paths,
                    "reason": e.reason,
                }
                for e in self.exceptions_applied
            ],
        }

    def to_sarif(self) -> dict[str, Any]:
        return {
            "version": "2.1.0",
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "jcode-quality-gate",
                            "version": "1.0.0",
                        }
                    },
                    "results": [
                        {
                            "ruleId": r.rule_id,
                            "level": "error" if r.severity == SeverityLevel.ERROR else "warning",
                            "message": {"text": r.message},
                            "properties": r.details,
                        }
                        for r in self.results
                        if not r.passed
                    ],
                }
            ],
        }


class BaselineError(Exception):
    """基线文件为退役旧格式时抛出（ADR-091）。"""


class BaselineManager:
    """基线管理器（计数模型，ADR-091 收敛至棘轮基线 schema）。

    基线格式与 tools/scripts/hooks/baseline.py 的棘轮基线共用同一模型：
    {"version": "1.0", "files": {路径: {问题键: 计数}}}。问题键采用棘轮侧
    _issue_key（类型 + 归一化消息），容忍行号漂移；比较以计数差为准：
    当前计数超过基线的部分计为新增（含计数上升），基线中多出的计为已修复。
    """

    def __init__(self, config: BaselineConfig | None = None):
        self.config = config or BaselineConfig()
        self.baseline_path = Path(self.config.path)
        self._baseline_cache: dict[str, Any] = {"files": {}}

    def _current_index(self, results: list[CheckResult]) -> dict[str, dict[str, list[dict[str, Any]]]]:
        """展开 CheckResult 的 issues，按文件归集为问题键 -> 明细列表（计数 = 列表长度）。"""
        index: dict[str, dict[str, list[dict[str, Any]]]] = {}
        for r in results:
            for issue in r.issues:
                key = _issue_key({"type": issue.rule_id, "message": issue.message})
                index.setdefault(issue.file, {}).setdefault(key, []).append(
                    {
                        "rule_id": issue.rule_id,
                        "line": issue.line,
                        "col": issue.column,
                        "severity": issue.severity,
                        "message": issue.message,
                    }
                )
        return index

    def _to_counts(self, index: dict[str, dict[str, list[dict[str, Any]]]]) -> dict[str, dict[str, int]]:
        """明细索引转计数模型（基线文件格式）。"""
        return {f: {k: len(v) for k, v in per_file.items()} for f, per_file in index.items()}

    def load_baseline(self, path: str | Path | None = None) -> dict[str, Any]:
        """加载基线（棘轮计数 schema）；缺省读配置路径，旧明细格式显式报错。"""
        p = Path(path) if path is not None else self.baseline_path
        if not p.exists():
            logger.warning("基线文件不存在: %s", p)
            return {"version": "1.0", "files": {}}
        data = json.loads(p.read_text(encoding="utf-8"))
        for f, per_file in data.get("files", {}).items():
            for k, v in per_file.items():
                if not isinstance(v, int):
                    raise BaselineError(
                        f"基线 {p} 中 {f}#{k} 为旧明细格式 (ADR-091 已退役)，"
                        "请运行 baseline recompute 以棘轮计数 schema 重生成"
                    )
        self._baseline_cache = data
        return data

    def save_baseline(self, baseline: dict[str, Any], path: str | Path | None = None) -> None:
        """保存基线为棘轮计数 schema（缺省写配置路径；写入前剔除空文件与零计数）。"""
        files = {
            f: {k: c for k, c in per_file.items() if c > 0}
            for f, per_file in baseline.get("files", {}).items()
            if any(c > 0 for c in per_file.values())
        }
        p = Path(path) if path is not None else self.baseline_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps({"version": "1.0", "files": files}, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        self._baseline_cache = {"version": "1.0", "files": files}

    def get_baseline(self) -> dict[str, Any]:
        """取当前缓存基线（未加载时读配置路径）。"""
        if not self._baseline_cache.get("files"):
            return self.load_baseline(self.baseline_path)
        return self._baseline_cache

    def update_baseline(self, issues: list[CheckResult]) -> dict[str, Any]:
        """由检查结果生成计数基线并落盘（实现 _ensure_baseline 的回调契约）。"""
        baseline = {"version": "1.0", "files": self._to_counts(self._current_index(issues))}
        self.save_baseline(baseline, self.baseline_path)
        return baseline

    def compare_with_baseline(
        self, current_issues: list[CheckResult], baseline: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """计数差比较：当前超出基线的明细计为新增，基线多出的计为已修复。"""
        if baseline is None:
            baseline = self.get_baseline()
        base_files: dict[str, Any] = baseline.get("files", {})
        current = self._current_index(current_issues)
        new_issues: list[dict[str, Any]] = []
        fixed_count = 0
        unchanged_count = 0
        for f, per_key in current.items():
            base_per_key: dict[str, int] = base_files.get(f, {})
            for k, details in per_key.items():
                base_count = base_per_key.get(k, 0)
                unchanged_count += min(len(details), base_count)
                new_issues.extend(details[base_count:])
        for f, per_key in base_files.items():
            current_per_key = current.get(f, {})
            for k, base_count in per_key.items():
                fixed_count += max(0, base_count - len(current_per_key.get(k, [])))
        return {
            "new": new_issues,
            "fixed_count": fixed_count,
            "unchanged_count": unchanged_count,
            "summary": {
                "new_count": len(new_issues),
                "fixed_count": fixed_count,
                "unchanged_count": unchanged_count,
            },
        }


class ExceptionManager:
    """例外管理器"""

    def __init__(self, config: GovernanceConfig | None = None):
        self.config = config or get_config()
        self.exceptions: list[ExceptionRule] = list(self.config.exceptions)

    def add_exception(
        self,
        rule_id: str,
        paths: list[str],
        reason: str,
        expires: str | None = None,
        severity: SeverityLevel = SeverityLevel.WARNING,
        created_by: str = "",
    ) -> ExceptionRule:
        """添加例外规则"""
        import uuid

        exc = ExceptionRule(
            id=str(uuid.uuid4())[:8],
            rule=rule_id,
            paths=paths,
            reason=reason,
            expires=expires,
            severity=severity,
            created_by=created_by,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
        )
        self.exceptions.append(exc)
        return exc

    def remove_exception(self, exception_id: str) -> bool:
        """移除例外规则"""
        for i, exc in enumerate(self.exceptions):
            if exc.id == exception_id:
                self.exceptions.pop(i)
                return True
        return False

    def get_active_exceptions(self, rule_id: str | None = None) -> list[ExceptionRule]:
        """获取当前有效的例外.

        V2.20 P4-4 拆分: 从 _is_expired 抽取过期判断, 主函数仅负责规则过滤 + 列表构造.
        """
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        active = []
        for exc in self.exceptions:
            if rule_id and exc.rule != rule_id:
                continue
            if self._is_expired(exc, now):
                continue
            active.append(exc)
        return active

    def _is_expired(self, exc: ExceptionRule, now: datetime) -> bool:
        """判断例外是否已过期.

        Args:
            exc: 例外规则
            now: 当前 UTC 时间

        Returns:
            True if exc.expires 存在且早于 now, 或 expires 解析失败 (按原行为放行)
        """
        if not exc.expires:
            return False
        try:
            exp_date = datetime.fromisoformat(exc.expires)
        except ValueError:
            return False
        return exp_date < now

    def is_excepted(self, file_path: str, rule_id: str, line: int | None = None) -> ExceptionRule | None:
        """检查文件/规则是否有例外"""
        for exc in self.get_active_exceptions(rule_id):
            # 简单的 glob 匹配
            import fnmatch

            for pattern in exc.paths:
                if fnmatch.fnmatch(file_path, pattern):
                    return exc
        return None

    def apply_exceptions(self, results: list[CheckResult]) -> list[CheckResult]:
        """应用例外规则到检查结果"""
        filtered_results = []
        for result in results:
            filtered_issues = []
            for issue in result.issues:
                exc = self.is_excepted(result.file, issue.rule_id, issue.line)
                if exc:
                    # 降级严重性
                    if exc.severity == SeverityLevel.INFO:
                        continue  # 完全忽略
                    # 创建降级后的 issue
                    filtered_issues.append(
                        Issue(
                            rule_id=issue.rule_id,
                            severity=exc.severity.value,
                            category=issue.category,
                            file=issue.file,
                            line=issue.line,
                            column=issue.column,
                            message=f"[EXCEPTED] {issue.message}",
                        )
                    )
                else:
                    filtered_issues.append(issue)

            filtered_results.append(
                CheckResult(
                    file=result.file,
                    issues=filtered_issues,
                    language=result.language,
                    skipped=result.skipped,
                )
            )

        return filtered_results


class QualityGateEngine:
    """质量门禁引擎"""

    def __init__(self, config: GovernanceConfig | None = None):
        self.config = config or get_config()
        self.baseline_manager = BaselineManager(self.config.baseline)
        self.exception_manager = ExceptionManager(self.config)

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


def run_quality_gate(
    check_results: list[CheckResult],
    gate_name: str = "default",
    baseline: dict[str, Any] | None = None,
    output_format: str = "text",
    output_file: Path | None = None,
) -> QualityGateReport:
    """便捷函数: 运行质量门禁"""
    engine = QualityGateEngine()
    report = engine.evaluate(check_results, gate_name, baseline)

    # 输出
    if output_format == "json" and output_file:
        output_file.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    elif output_format == "sarif" and output_file:
        output_file.write_text(json.dumps(report.to_sarif(), indent=2))

    return report
