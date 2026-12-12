"""反馈与汇总报告混入（ADR-106 拆分）。

仅组合类（门面 _case_quality.CaseStudyQualityAnalyzer）完整；直接导入本混入将缺其余域方法。
"""

from __future__ import annotations

from typing import Any

from tools.scripts._case_quality_models import QualityMetrics


class _CaseQualityReportMixin:
    """反馈与汇总报告（见模块 docstring：消费须从门面导入组合类）。"""

    def _generate_feedback(self, metrics: QualityMetrics, content: str) -> None:
        """Generate issues and strengths based on analysis.

        V2.20 P4-19 拆分: 抽 _add_threshold_feedback 收口阈值判定 + issue/strength 添加,
        主函数 5 段委托, 每段 1 行.
        """
        self._add_threshold_feedback(
            metrics,
            metrics.authenticity_score,
            low_issue="Low authenticity - missing concrete evidence (links, commits, file paths)",
            high_strength="High authenticity with concrete references",
        )
        self._add_threshold_feedback(
            metrics,
            metrics.efficiency_credibility,
            low_issue="Efficiency data lacks credibility - missing or unrealistic tables",
            high_strength="Credible efficiency data with validated calculations",
        )
        self._add_threshold_feedback(
            metrics,
            metrics.insight_quality,
            low_issue="Insights are vague or insufficient - need specific, actionable findings",
            high_strength="High-quality specific insights with code/tool references",
        )
        if metrics.completeness < 70:
            metrics.issues.append("Missing required sections")
        self._add_threshold_feedback(
            metrics,
            metrics.cross_references,
            low_issue="Poor cross-referencing - not linked in INDEX.md/MOC.md",
            high_strength="Well integrated with knowledge base",
            low_threshold=30,
            high_threshold=70,
        )

    def _add_threshold_feedback(
        self,
        metrics: QualityMetrics,
        score: float,
        low_issue: str,
        high_strength: str,
        low_threshold: int = 50,
        high_threshold: int = 80,
    ) -> None:
        """根据分数阈值添加 issue (低) 或 strength (高) 反馈.

        Args:
            metrics: 指标对象 (in-place 修改)
            score: 当前分数
            low_issue: 分数 < low_threshold 时添加的 issue
            high_strength: 分数 > high_threshold 时添加的 strength
            low_threshold: 低分阈值 (默认 50)
            high_threshold: 高分阈值 (默认 80)
        """
        if score < low_threshold:
            metrics.issues.append(low_issue)
        elif score > high_threshold:
            metrics.strengths.append(high_strength)

    def _build_summary(
        self,
        metrics_list: list[QualityMetrics],
    ) -> dict[str, Any]:
        """构建 summary 段: 平均分 + 三档分类.

        V2.18 P3-1 拆分: 从 generate_report (C=17) 抽出.
        V2.20 P4-17 拆分: 抽 _compute_average_scores 收口 6 项均值,
        _categorize_scores 收口三档分类.
        """
        averages = self._compute_average_scores(metrics_list)
        categories = self._categorize_scores(metrics_list)

        return {
            "total_cases": len(metrics_list),
            "average_scores": averages,
            "categories": categories,
        }

    def _compute_average_scores(self, metrics_list: list[QualityMetrics]) -> dict[str, float]:
        """计算 6 项平均分 (overall/authenticity/efficiency/insight/completeness/cross).

        V2.20 P4-33 拆分: 抽 _avg_score 收口单指标均值计算, 6 项字段各调一次.

        Args:
            metrics_list: 案例指标列表

        Returns:
            {key: rounded_avg}
        """
        return {
            "overall": self._avg_score(metrics_list, "overall_score"),
            "authenticity": self._avg_score(metrics_list, "authenticity_score"),
            "efficiency_credibility": self._avg_score(metrics_list, "efficiency_credibility"),
            "insight_quality": self._avg_score(metrics_list, "insight_quality"),
            "completeness": self._avg_score(metrics_list, "completeness"),
            "cross_references": self._avg_score(metrics_list, "cross_references"),
        }

    def _avg_score(self, metrics_list: list[QualityMetrics], attr: str) -> float:
        """计算 metrics_list 中指定属性的均值 (rounded to 1 decimal).

        Args:
            metrics_list: 案例指标列表
            attr: QualityMetrics 属性名

        Returns:
            均值 (rounded)
        """
        n = len(metrics_list)
        return round(sum(getattr(m, attr) for m in metrics_list) / n, 1)

    def _categorize_scores(self, metrics_list: list[QualityMetrics]) -> dict[str, int]:
        """按 overall_score 分为三档 (excellent/good/needs_improvement).

        V2.20 P4-34 拆分: 抽 _count_at_or_above 收口分数阈值判定,
        三档各调一次.

        Args:
            metrics_list: 案例指标列表

        Returns:
            {category: count}
        """
        return {
            "excellent": self._count_at_or_above(metrics_list, 80),
            "good": len(metrics_list) - self._count_at_or_above(metrics_list, 80) - self._count_below(metrics_list, 60),
            "needs_improvement": self._count_below(metrics_list, 60),
        }

    def _count_at_or_above(self, metrics_list: list[QualityMetrics], threshold: int) -> int:
        """统计 overall_score >= threshold 的案例数.

        Args:
            metrics_list: 案例指标列表
            threshold: 分数阈值

        Returns:
            达标数
        """
        return sum(1 for m in metrics_list if m.overall_score >= threshold)

    def _count_below(self, metrics_list: list[QualityMetrics], threshold: int) -> int:
        """统计 overall_score < threshold 的案例数.

        Args:
            metrics_list: 案例指标列表
            threshold: 分数阈值

        Returns:
            未达标数
        """
        return sum(1 for m in metrics_list if m.overall_score < threshold)

    def _build_extremes(
        self,
        sorted_metrics: list[QualityMetrics],
        count: int = 5,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """构建 top/bottom cases (按分数排序).

        V2.18 P3-1 拆分: 从 generate_report (C=17) 抽出.
        返回 (top_cases, bottom_cases) 元组.
        """
        case_summary = [{"name": m.case_name, "score": round(m.overall_score, 1)} for m in sorted_metrics]
        return case_summary[:count], case_summary[-count:]

    def _build_detailed(
        self,
        sorted_metrics: list[QualityMetrics],
    ) -> list[dict[str, Any]]:
        """构建 detailed 段: 每个 case 的完整指标.

        V2.18 P3-1 拆分: 从 generate_report (C=17) 抽出.
        """
        return [
            {
                "case": m.case_name,
                "overall": round(m.overall_score, 1),
                "authenticity": round(m.authenticity_score, 1),
                "efficiency": round(m.efficiency_credibility, 1),
                "insight": round(m.insight_quality, 1),
                "completeness": round(m.completeness, 1),
                "cross_refs": round(m.cross_references, 1),
                "issues": m.issues,
                "strengths": m.strengths,
            }
            for m in sorted_metrics
        ]

    def generate_report(self, metrics_list: list[QualityMetrics]) -> dict[str, Any]:
        """Generate comprehensive quality report (orchestrator).

        V2.18 P3-1 拆分: 从 C=17 / 100+ 行主函数拆出 3 个 _build_* helper.
        主函数仅负责: 排序 → 4 段构建 → 合并.
        """
        if not metrics_list:
            return {"error": "No case studies analyzed"}

        sorted_metrics = sorted(metrics_list, key=lambda m: m.overall_score, reverse=True)

        top_cases, bottom_cases = self._build_extremes(sorted_metrics)

        return {
            "summary": self._build_summary(metrics_list),
            "top_cases": top_cases,
            "bottom_cases": bottom_cases,
            "common_issues": self._aggregate_issues(metrics_list),
            "common_strengths": self._aggregate_strengths(metrics_list),
            "detailed": self._build_detailed(sorted_metrics),
        }

    def _aggregate_issues(self, metrics_list: list[QualityMetrics]) -> dict[str, int]:
        """Aggregate common issues."""
        issues_count: dict[str, int] = {}
        for m in metrics_list:
            for issue in m.issues:
                issues_count[issue] = issues_count.get(issue, 0) + 1
        return dict(sorted(issues_count.items(), key=lambda x: x[1], reverse=True))

    def _aggregate_strengths(self, metrics_list: list[QualityMetrics]) -> dict[str, int]:
        """Aggregate common strengths."""
        strengths_count: dict[str, int] = {}
        for m in metrics_list:
            for strength in m.strengths:
                strengths_count[strength] = strengths_count.get(strength, 0) + 1
        return dict(sorted(strengths_count.items(), key=lambda x: x[1], reverse=True))
