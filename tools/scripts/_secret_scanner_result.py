"""扫描结果域真源（ADR-103 模式拆分）：SecretScanResult 单类定义。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from tools.scripts._secret_scanner_finding import SecretFinding


@dataclass
class SecretScanResult:
    """扫描结果"""

    findings: list[SecretFinding] = field(default_factory=list)
    scanned_files: int = 0
    scan_duration_ms: int = 0
    tools_used: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def has_critical(self) -> bool:
        return any(f.severity == "critical" for f in self.findings)

    @property
    def has_high(self) -> bool:
        return any(f.severity == "high" for f in self.findings)

    def to_sarif(self) -> dict[str, Any]:
        """转换为 SARIF 报告"""
        return {
            "version": "2.1.0",
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [
                {
                    "tool": {"driver": {"name": "jcode-secret-scan", "version": "1.0.0", "rules": []}},
                    "results": [f.to_sarif() for f in self.findings],
                }
            ],
        }

    def to_json(self) -> str:
        return json.dumps(
            {
                "findings": [f.__dict__ for f in self.findings],
                "scanned_files": self.scanned_files,
                "scan_duration_ms": self.scan_duration_ms,
                "tools_used": self.tools_used,
                "errors": self.errors,
            },
            indent=2,
            ensure_ascii=False,
        )


__all__ = ["SecretScanResult"]
