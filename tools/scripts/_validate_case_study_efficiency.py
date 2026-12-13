"""内容域混入：效率表格校验。

仅组合类（门面 tools.scripts.validate_case_study.CaseStudyValidator）完整；
直接导入本混入将缺其他域方法。方法体自原文件逐字搬移。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tools.scripts._case_study_common import (
    extract_table_rows,
    has_efficiency_table,
    parse_efficiency_values,
)
from tools.scripts._validate_case_study_base import _ValidatorStateMixin


class _ValidatorEfficiencyMixin(_ValidatorStateMixin):
    """内容域-效率表格（见模块 docstring：消费须从门面导入组合类）。"""

    if TYPE_CHECKING:

        def _add_error(self, msg: str, file: str = "", line: int = 0) -> None: ...
        def _add_warning(self, msg: str, file: str = "", line: int = 0) -> None: ...

    def _check_efficiency_table(self, content: str) -> None:
        """Validate efficiency comparison table."""
        if not self._has_efficiency_table(content):
            self._add_new_submission_warning(
                "Missing efficiency comparison table with required columns (required for new submissions)",
                "README.md",
            )
            return

        data_rows = self._extract_table_rows(content)
        if not data_rows:
            self._add_error("Efficiency table found but no data rows")
            return

        self._validate_table_rows(data_rows)

    def _has_efficiency_table(self, content: str) -> bool:
        """Check if content has an efficiency table."""
        return has_efficiency_table(content)

    def _extract_table_rows(self, content: str) -> list[str]:
        """Extract table data rows from content."""
        return extract_table_rows(content)

    def _validate_table_rows(self, data_rows: list[str]) -> None:
        """Validate table data rows."""
        for row in data_rows:
            if row.strip() in ["|---|", "| --- |", "|:---|"]:
                continue
            cols = [c.strip() for c in row.split("|")[1:-1]]
            if len(cols) >= 4:
                stage, traditional, ai, boost = cols[:4]
                if stage in ["总计", "总计 "] or "总计" in stage:
                    self._validate_boost_calculation(traditional, ai, boost)

    def _validate_boost_calculation(self, traditional: str, ai: str, boost: str) -> None:
        """Validate that boost = traditional / ai (in hours)."""
        try:
            parsed = self._parse_efficiency_values(traditional, ai, boost)
            if parsed:
                t_hours, a_hours, boost_val = parsed
                self._check_boost_accuracy(traditional, ai, t_hours, a_hours, boost_val)
        except (ValueError, AttributeError):
            self._add_warning(
                f"Could not parse efficiency values: {traditional} / {ai} → {boost}",
                "README.md",
            )

    def _parse_efficiency_values(self, traditional: str, ai: str, boost: str) -> tuple[float, float, float] | None:
        """Parse efficiency values from table cells."""
        return parse_efficiency_values(traditional, ai, boost)

    def _check_boost_accuracy(
        self,
        traditional: str,
        ai: str,
        t_hours: float,
        a_hours: float,
        boost_val: float,
    ) -> None:
        """Check if calculated boost matches claimed boost."""
        expected = t_hours / a_hours
        if abs(expected - boost_val) > 0.5:
            self._add_warning(
                f"Boost calculation may be off: {traditional} / {ai} = {expected:.1f}x, claimed {boost_val}x",
                "README.md",
            )
