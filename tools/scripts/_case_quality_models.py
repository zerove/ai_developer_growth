"""案例质量指标数据类（ADR-106 拆分：QualityMetrics 真源）。"""

from dataclasses import dataclass, field


@dataclass
class QualityMetrics:
    """Quality metrics for a case study."""

    case_name: str
    authenticity_score: float = 0.0  # 0-100
    efficiency_credibility: float = 0.0  # 0-100
    insight_quality: float = 0.0  # 0-100
    completeness: float = 0.0  # 0-100
    cross_references: float = 0.0  # 0-100
    overall_score: float = 0.0  # 0-100
    issues: list[str] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
