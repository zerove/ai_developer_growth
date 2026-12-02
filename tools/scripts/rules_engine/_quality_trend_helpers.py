"""Quality trend 计算 helper。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ._quality_trend_models import TrendDelta
from .models import CheckResult


def _aggregate_results(results: list[CheckResult]) -> dict[str, Any]:
    """Aggregate check results into metrics."""
    categories: dict[str, int] = {}
    rule_counts: dict[str, int] = {}
    languages: dict[str, int] = {}
    errors = warnings = info_count = 0
    semantic_issues = 0

    for result in results:
        lang = result.language or "unknown"
        languages[lang] = languages.get(lang, 0) + 1

        for issue in result.issues:
            categories[issue.category] = categories.get(issue.category, 0) + 1
            rule_counts[issue.rule_id] = rule_counts.get(issue.rule_id, 0) + 1

            if issue.severity == "error":
                errors += 1
            elif issue.severity == "warning":
                warnings += 1
            else:
                info_count += 1

            if issue.rule_id.startswith("semantic-"):
                semantic_issues += 1

    return {
        "categories": categories,
        "rule_counts": rule_counts,
        "languages": languages,
        "errors": errors,
        "warnings": warnings,
        "info_count": info_count,
        "semantic_issues": semantic_issues,
    }


def _detect_hallucinations(dirpath: Path) -> int:
    """Detect hallucinations and return count."""
    try:
        from tools.scripts.rules_engine.hallucination_detector import (
            detect_hallucinations,
        )

        h_report = detect_hallucinations(dirpath)
        return h_report.total_findings
    except ImportError:
        return 0


def _calculate_delta(prev_val: int, curr_val: int, lower_is_better: bool | None) -> tuple[int, float, str]:
    """Calculate delta between two values."""
    change = curr_val - prev_val
    pct = (change / prev_val * 100) if prev_val > 0 else (100 if change > 0 else 0)

    if lower_is_better is None:
        direction = "unchanged"
    elif change < 0:
        direction = "improved"
    elif change > 0:
        direction = "regressed"
    else:
        direction = "unchanged"

    return change, pct, direction


def _get_comparison_metrics() -> list[tuple[str, str, bool | None]]:
    """Get list of metrics to compare."""
    return [
        ("total_issues", "Total Issues", False),
        ("errors", "Errors", False),
        ("warnings", "Warnings", False),
        ("semantic_issues", "Semantic Issues", False),
        ("hallucination_findings", "Hallucination Findings", False),
        ("total_files", "Files Scanned", None),
    ]


def _metric_regression_message(delta: TrendDelta) -> str | None:
    """回归指标对应的建议文案 (Phase 36c cc 拆分: 从 _generate_recommendations 抽出)."""
    if delta.metric == "Errors" and delta.change > 0:
        return f"Errors increased by {delta.change}. Investigate new error patterns."
    if delta.metric == "Semantic Issues" and delta.change > 0:
        return f"Semantic issues increased by {delta.change}. Check for new code without proper structure."
    if delta.metric == "Hallucination Findings" and delta.change > 0:
        return f"Hallucination patterns increased by {delta.change}. Review recent AI-generated code."
    return None
