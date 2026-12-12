"""洞察分析（与完整性域同模块，共用 _count_specific_insights）混入（ADR-106 拆分）。

仅组合类（门面 _case_quality.CaseStudyQualityAnalyzer）完整；直接导入本混入将缺其余域方法。
"""

from __future__ import annotations

import re
from pathlib import Path

from tools.scripts._case_study_common import (
    extract_insights_section,
    extract_numbered_insights,
)


class _CaseQualityInsightsMixin:
    """洞察分析（与完整性域同模块，共用 _count_specific_insights）（见模块 docstring：消费须从门面导入组合类）。"""

    index_content: str
    moc_content: str

    def _analyze_insights(self, content: str) -> float:
        """Score insight quality and specificity.

        V2.20 P4-22 拆分: 抽 _count_specific_insights 收口 specific 检查,
        _count_code_references 收口 code_refs regex.
        主函数仅 3 段分数累加.
        """
        score = 0.0
        max_score = 100.0

        insights_text = self._extract_insights_section(content)
        if not insights_text:
            return 0.0
        score += 20  # Has insights section

        insights = self._extract_numbered_insights(insights_text)
        if not insights:
            return min(max_score, score)

        score += min(len(insights) * 10, 40)
        score += min(self._count_specific_insights(insights) * 5, 25)
        score += min(self._count_code_references(insights) * 5, 15)
        return min(max_score, score)

    def _count_specific_insights(self, insights: list[str]) -> int:
        """统计具体洞察 (含具体细节) 数.

        Args:
            insights: 编号洞察列表

        Returns:
            满足 _is_specific_insight 的数量
        """
        return sum(1 for i in insights if self._is_specific_insight(i))

    def _count_code_references(self, insights: list[str]) -> int:
        """统计含代码/模式引用的洞察数.

        Args:
            insights: 编号洞察列表

        Returns:
            含 函数/类/模块/API/pattern/模式 关键字的数量
        """
        return sum(1 for i in insights if re.search(r"(函数|类|模块|API|pattern|模式|pattern)", i))

    def _extract_insights_section(self, content: str) -> str:
        """Extract insights section from content."""
        return extract_insights_section(content, stop_at_next_section=True)

    def _extract_numbered_insights(self, insights_text: str) -> list[str]:
        """Extract numbered insights."""
        return extract_numbered_insights(insights_text)

    def _is_specific_insight(self, insight: str) -> bool:
        """Check if insight is specific (has numbers, code refs, etc.)."""
        # Has specific numbers
        if re.search(r"\d+\.?\d*\s*(x|%|hours?|minutes?|times?)", insight):
            return True
        # References specific code patterns
        if re.search(r"(函数|类|模块|API|pattern|模式|工具|技术|方法)", insight):
            return True
        # Mentions specific tools/tech
        return bool(re.search(r"(Claude|GPT|Cursor|Copilot|ruff|mypy|pytest|ADG|AST|MCP)", insight))

    def _analyze_completeness(self, content: str) -> float:
        """Score completeness of required sections."""
        required = [
            "背景",
            "AI 协作",
            "效率",
            "洞察",
            "适用场景",
            "交付物",
            "提交前检查",
        ]
        found = 0
        for req in required:
            if req in content:
                found += 1

        base_score = (found / len(required)) * 70

        # Bonus for detailed sections
        detailed_sections = [
            ("效率对比", 10),
            ("交付物清单", 10),
            ("适用场景", 10),
        ]
        for section, bonus in detailed_sections:
            if section in content:
                base_score += bonus

        return min(100, base_score)

    def _analyze_cross_references(self, content: str, case_name: str) -> float:
        """Score cross-references to INDEX.md and MOC.md.

        V2.20 P4-20 拆分: 抽 _count_valid_wikilinks 收口 wikilink 解析 + 存在性检查,
        主函数仅 3 段分数累加.
        """
        score = 0.0
        max_score = 100.0

        wikilinks = re.findall(r"\[\[([^\]]+)\]\]", content)
        if wikilinks:
            valid_wikilinks = self._count_valid_wikilinks(wikilinks)
            score += min(len(wikilinks) * 5, 30)
            score += min(valid_wikilinks * 10, 40)

        if case_name in self.index_content:
            score += 20
        if case_name in self.moc_content:
            score += 10

        return min(max_score, score)

    def _count_valid_wikilinks(self, wikilinks: list[str]) -> int:
        """统计指向真实存在文件的 wikilink 数.

        V2.20 P4-36 拆分: 抽 _is_valid_wikilink_target 收口 wikilink 有效性判定,
        _parse_wikilink_target 收口 alias 拆分.
        主函数仅遍历 + 委托.

        Args:
            wikilinks: [[target]] 或 [[target|alias]] 列表

        Returns:
            有效 (文件存在) wikilink 数
        """
        return sum(1 for link in wikilinks if self._is_valid_wikilink_target(link))

    def _is_valid_wikilink_target(self, link: str) -> bool:
        """判断 wikilink 是否指向真实存在文件 (含 alias 拆分 + 路径前缀 + 存在性).

        Args:
            link: 单个 wikilink 字符串 (如 'docs/foo|alias')

        Returns:
            True if 有效 wikilink 目标
        """
        target = self._parse_wikilink_target(link)
        if not target.startswith(("docs/", "examples/")):
            return False
        target_path = Path(target)
        return target_path.exists() or target_path.with_suffix(".md").exists()

    def _parse_wikilink_target(self, link: str) -> str:
        """解析 wikilink 字符串, 返回 target 部分 (无 alias).

        Args:
            link: wikilink 字符串

        Returns:
            target 路径 (无 |alias 后缀)
        """
        return link.split("|")[0].strip() if "|" in link else link.strip()
