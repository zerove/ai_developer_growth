"""质量门禁报告模型（ADR-108 拆分自 quality_gate.py）。

GateResult 与 QualityGateReport 自原 quality_gate.py 逐字搬移，行为不变。
真源在本模块，门面 quality_gate.py 仅再导出。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from tools.scripts.config import ExceptionRule, SeverityLevel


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
