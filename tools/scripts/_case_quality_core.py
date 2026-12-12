"""加载/入口与单案例协调混入（ADR-106 拆分）。

仅组合类（门面 _case_quality.CaseStudyQualityAnalyzer）完整；直接导入本混入将缺其余域方法。
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._case_quality_models import QualityMetrics
from tools.scripts._paths import REPO_ROOT


class _CaseQualityCoreMixin:
    """加载/入口与单案例协调（见模块 docstring：消费须从门面导入组合类）。"""

    case_studies_dir: Path
    index_content: str
    moc_content: str

    if TYPE_CHECKING:

        def _analyze_authenticity(self, content: str) -> float: ...
        def _analyze_efficiency(self, content: str) -> float: ...
        def _analyze_insights(self, content: str) -> float: ...
        def _analyze_completeness(self, content: str) -> float: ...
        def _analyze_cross_references(self, content: str, case_name: str) -> float: ...
        def _generate_feedback(self, metrics: QualityMetrics, content: str) -> None: ...

    def __init__(self, case_studies_dir: Path | None = None):
        self.case_studies_dir = case_studies_dir or REPO_ROOT / "docs" / "case-studies"
        self.index_content = self._load_index()
        self.moc_content = self._load_moc()

    def _load_index(self) -> str:
        """Load INDEX.md for cross-reference checking."""
        index_path = REPO_ROOT / "INDEX.md"
        if index_path.exists():
            return index_path.read_text(encoding="utf-8")
        return ""

    def _load_moc(self) -> str:
        """Load MOC.md for cross-reference checking."""
        moc_path = REPO_ROOT / "docs" / "MOC.md"
        if moc_path.exists():
            return moc_path.read_text(encoding="utf-8")
        return ""

    def analyze_all(self) -> list[QualityMetrics]:
        """Analyze all case studies.

        V2.20 P4-24 拆分: 抽 _should_skip_case 收口 3 守卫 (dir/md/隐藏/模板),
        主函数仅遍历 + 委托.
        """
        results: list[QualityMetrics] = []
        for case_path in sorted(self.case_studies_dir.iterdir()):
            if self._should_skip_case(case_path):
                continue
            metrics = self.analyze_case(case_path)
            results.append(metrics)
        return results

    def _should_skip_case(self, case_path: Path) -> bool:
        """判断 case 路径是否应跳过 (非 case_study 或 隐藏文件/模板).

        Args:
            case_path: 案例路径

        Returns:
            True if 应跳过
        """
        if not (case_path.is_dir() or case_path.suffix == ".md"):
            return True
        if case_path.name.startswith("."):
            return True
        return case_path.name == "TEMPLATE-community.md"

    def analyze_case(self, case_path: Path) -> QualityMetrics:
        """Analyze a single case study."""
        # Support both flat .md and directory with README.md
        readme_path = case_path
        if case_path.is_dir():
            readme_path = case_path / "README.md"

        if not readme_path.exists():
            return QualityMetrics(
                case_name=case_path.name,
                issues=["Missing README.md or case study file"],
            )

        content = readme_path.read_text(encoding="utf-8")
        case_name = case_path.name.replace(".md", "")

        metrics = QualityMetrics(case_name=case_name)

        # Analyze each dimension
        metrics.authenticity_score = self._analyze_authenticity(content)
        metrics.efficiency_credibility = self._analyze_efficiency(content)
        metrics.insight_quality = self._analyze_insights(content)
        metrics.completeness = self._analyze_completeness(content)
        metrics.cross_references = self._analyze_cross_references(content, case_name)

        # Calculate overall score (weighted)
        weights = {
            "authenticity": 0.25,
            "efficiency": 0.25,
            "insight": 0.20,
            "completeness": 0.15,
            "cross_refs": 0.15,
        }
        metrics.overall_score = (
            metrics.authenticity_score * weights["authenticity"]
            + metrics.efficiency_credibility * weights["efficiency"]
            + metrics.insight_quality * weights["insight"]
            + metrics.completeness * weights["completeness"]
            + metrics.cross_references * weights["cross_refs"]
        )

        # Generate issues and strengths
        self._generate_feedback(metrics, content)

        return metrics
