"""Quality trend 数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class QualitySnapshot:
    """A point-in-time quality measurement."""

    timestamp: float
    total_files: int
    total_issues: int
    errors: int
    warnings: int
    info: int
    categories: dict[str, int] = field(default_factory=dict)
    rule_counts: dict[str, int] = field(default_factory=dict)
    languages: dict[str, int] = field(default_factory=dict)
    semantic_issues: int = 0
    hallucination_findings: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "total_files": self.total_files,
            "total_issues": self.total_issues,
            "errors": self.errors,
            "warnings": self.warnings,
            "info": self.info,
            "categories": self.categories,
            "rule_counts": self.rule_counts,
            "languages": self.languages,
            "semantic_issues": self.semantic_issues,
            "hallucination_findings": self.hallucination_findings,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> QualitySnapshot:
        return cls(
            timestamp=data["timestamp"],
            total_files=data["total_files"],
            total_issues=data["total_issues"],
            errors=data.get("errors", 0),
            warnings=data.get("warnings", 0),
            info=data.get("info", 0),
            categories=data.get("categories", {}),
            rule_counts=data.get("rule_counts", {}),
            languages=data.get("languages", {}),
            semantic_issues=data.get("semantic_issues", 0),
            hallucination_findings=data.get("hallucination_findings", 0),
        )


@dataclass
class TrendDelta:
    """Change between two snapshots."""

    metric: str
    previous: int | float
    current: int | float
    change: int | float
    change_pct: float
    direction: str  # "improved", "regressed", "unchanged"


@dataclass
class TrendReport:
    """Report of quality trends over time."""

    snapshot_count: int
    latest: QualitySnapshot | None
    deltas: list[TrendDelta] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)

    def has_regressions(self) -> bool:
        """Check if any metrics regressed."""
        return any(d.direction == "regressed" for d in self.deltas)
