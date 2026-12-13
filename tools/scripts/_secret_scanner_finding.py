"""秘钥发现域真源（ADR-103 模式拆分）：SecretFinding 单类定义。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SecretFinding:
    """单个秘钥发现"""

    tool: str  # gitleaks, trufflehog, detect-secrets
    rule_id: str
    file: str
    line: int
    column: int | None = None
    secret: str = ""
    entropy: float | None = None
    commit: str | None = None
    severity: str = "high"  # critical, high, medium, low
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_sarif(self) -> dict[str, Any]:
        """转换为 SARIF 格式"""
        return {
            "ruleId": self.rule_id,
            "level": "error" if self.severity in ("critical", "high") else "warning",
            "message": {"text": f"Secret detected: {self.rule_id}"},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": self.file},
                        "region": {
                            "startLine": self.line,
                            "startColumn": self.column or 1,
                        },
                    }
                }
            ],
            "properties": {
                "tool": self.tool,
                "entropy": self.entropy,
                "commit": self.commit,
                "secretPreview": self.secret[:8] + "..." if self.secret else "",
            },
        }


__all__ = ["SecretFinding"]
