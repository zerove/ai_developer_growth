"""真实性与效率评分混入（ADR-106 拆分）。

仅组合类（门面 _case_quality.CaseStudyQualityAnalyzer）完整；直接导入本混入将缺其余域方法。
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING


class _CaseQualityAuthenticityMixin:
    """真实性与效率评分（见模块 docstring：消费须从门面导入组合类）。"""

    # Patterns indicating real/authentic content
    AUTHENTICITY_PATTERNS = {
        "github_links": r"github\.com/[\w-]+/[\w-]+(/pull/\d+|/commit/[\w]+|/issues/\d+)?",
        "commit_hashes": r"\b[0-9a-f]{7,40}\b",
        "pr_numbers": r"#\d{1,5}",
        "file_paths": r"(src|tools|tests|docs|examples)/[\w/.-]+\.(py|ts|js|md|yml|yaml)",
        "cli_commands": r"(adg|ruff|mypy|pytest|git|docker|kubectl)\s+\w+",
        "error_messages": r"(Error|Exception|FAILED|traceback|line \d+)",
        "version_numbers": r"v?\d+\.\d+\.\d+",
        "timestamps": r"\d{4}-\d{2}-\d{2}",
    }

    # Vague/weak language patterns
    VAGUE_PATTERNS = [
        r"\b(很快|很高|很大|很多|很强|很方便|很高效|显著提升|大幅提升)\b",
        r"\b(significantly|dramatically|massively|huge|tons of)\b",
        r"10x|100x|1000x",  # Unrealistic claims
    ]

    # Strong/credible language patterns
    STRONG_PATTERNS = [
        r"\d+\.?\d*\s*[x%]",  # Specific multipliers/percentages
        r"\d+\.?\d*\s*(hours?|minutes?|days?|weeks?)",  # Specific time
        r"(reduced|increased|improved|decreased)\s+\d+",  # Specific changes
        r"(PR|commit|issue)\s*#?\d+",  # Specific references
    ]

    if TYPE_CHECKING:

        def _has_efficiency_table(self, content: str) -> bool: ...
        def _extract_table_rows(self, content: str) -> list[str]: ...
        def _score_table_rows(self, data_rows: list[str]) -> float: ...

    def _analyze_authenticity(self, content: str) -> float:
        """Score authenticity based on concrete evidence."""
        score = 0.0
        max_score = 100.0

        # Check for authenticity patterns
        found_patterns = 0
        for pattern_name, pattern in self.AUTHENTICITY_PATTERNS.items():
            matches = len(re.findall(pattern, content))
            if matches > 0:
                found_patterns += 1
                # Bonus for multiple matches
                score += min(matches * 5, 20)

        # Base score from pattern diversity
        score += (found_patterns / len(self.AUTHENTICITY_PATTERNS)) * 40

        # Check for vague language (penalty)
        vague_count = 0
        for pattern in self.VAGUE_PATTERNS:
            vague_count += len(re.findall(pattern, content, re.IGNORECASE))
        score -= vague_count * 5

        # Check for strong language (bonus)
        strong_count = 0
        for pattern in self.STRONG_PATTERNS:
            strong_count += len(re.findall(pattern, content, re.IGNORECASE))
        score += min(strong_count * 3, 30)

        return max(0, min(max_score, score))

    def _analyze_efficiency(self, content: str) -> float:
        """Score efficiency data credibility.

        V2.20 P4-21 拆分: 抽 _has_efficiency_table 收口 4 个 regex 模式匹配,
        _score_table_rows 收口行验证 + 真实值检查.
        主函数仅 3 段分数累加.
        """
        if not self._has_efficiency_table(content):
            return 0.0

        score = 30.0  # Has table
        data_rows = self._extract_table_rows(content)
        if data_rows:
            score += 20.0
            score += self._score_table_rows(data_rows)
        return min(100.0, score)
