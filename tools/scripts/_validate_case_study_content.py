"""内容域混入：洞察、适用场景、交付物与提交清单检查。

仅组合类（门面 tools.scripts.validate_case_study.CaseStudyValidator）完整；
直接导入本混入将缺其他域方法。方法体自原文件逐字搬移。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tools.scripts._case_study_common import (
    extract_insights_section,
    extract_numbered_insights,
)
from tools.scripts._validate_case_study_base import _ValidatorStateMixin


class _ValidatorContentMixin(_ValidatorStateMixin):
    """内容域-洞察/场景/交付物（见模块 docstring：消费须从门面导入组合类）。"""

    if TYPE_CHECKING:

        def _add_warning(self, msg: str, file: str = "", line: int = 0) -> None: ...
        def _add_new_submission_warning(self, msg: str, file: str = "", line: int = 0) -> None: ...

    def _check_insights(self, content: str) -> None:
        """Validate key insights quality."""
        insights_text = self._extract_insights_section(content)
        if not insights_text:
            self._add_new_submission_warning("Missing insights section (required for new submissions)", "README.md")
            return

        numbered = self._extract_numbered_insights(insights_text)
        if len(numbered) < 3:
            self._add_warning(
                f"Only {len(numbered)} numbered insights found. Recommend 3-5.",
                "README.md",
            )

        self._check_insights_specificity(insights_text)

    def _extract_insights_section(self, content: str) -> str:
        """Extract insights section from content."""
        return extract_insights_section(content)

    def _extract_numbered_insights(self, insights_text: str) -> list[str]:
        """Extract numbered insights from text."""
        return extract_numbered_insights(insights_text)

    def _check_insights_specificity(self, insights_text: str) -> None:
        """Check insights for specificity."""
        vague_terms = ["很快", "很高", "很大", "很多", "很强", "很方便", "很高效"]
        for term in vague_terms:
            if term in insights_text.lower() and "具体" not in insights_text.lower():
                self._add_warning(
                    f"Insights may be vague (contains '{term}'). Use specific numbers/patterns.",
                    "README.md",
                )
                break

    def _check_applicability(self, content: str) -> None:
        """Check applicability scenarios are marked."""
        if "适用场景" not in content:
            self._add_new_submission_warning("Missing 适用场景 section (required for new submissions)", "README.md")
            return

        # Check for checkboxes
        if "- [ ]" not in content and "- [x]" not in content:
            self._add_warning(
                "Applicability scenarios should use checkbox format (- [ ] / - [x])",
                "README.md",
            )

    def _check_deliverables(self, content: str) -> None:
        """Check deliverables checklist."""
        if "交付物清单" not in content:
            self._add_new_submission_warning("Missing 交付物清单 section (required for new submissions)", "README.md")
            return

        required_deliverables = [
            "PRD",
            "DESIGN",
            "代码",
            "测试",
            "数据",
            "洞察",
            "场景",
        ]
        missing = []
        for d in required_deliverables:
            if d not in content:
                missing.append(d)

        if missing:
            self._add_new_submission_warning(f"Missing deliverable checkboxes: {', '.join(missing)}", "README.md")

    def _check_submission_checklist(self, content: str) -> None:
        """Check submission checklist."""
        if "提交前检查" not in content:
            self._add_new_submission_warning("Missing 提交前检查 section", "README.md")

        required_checks = [
            "标题格式",
            "Label",
            "必填章节",
            "效率数据",
            "关键洞察",
            "代码/文档链接",
        ]
        missing = []
        for c in required_checks:
            if c not in content:
                missing.append(c)

        if missing:
            self._add_new_submission_warning(f"Submission checklist incomplete: {', '.join(missing)}", "README.md")
