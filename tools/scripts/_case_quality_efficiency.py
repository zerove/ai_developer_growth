"""效率表格校验混入（ADR-106 拆分）。

仅组合类（门面 _case_quality.CaseStudyQualityAnalyzer）完整；直接导入本混入将缺其余域方法。
"""

from __future__ import annotations

from tools.scripts._case_study_common import (
    extract_table_rows,
    has_efficiency_table,
    is_separator_row,
    is_table_header,
    parse_efficiency_values,
)


class _CaseQualityEfficiencyMixin:
    """效率表格校验（见模块 docstring：消费须从门面导入组合类）。"""

    def _has_efficiency_table(self, content: str) -> bool:
        """检查 content 是否含效率对比表格 (中英文 4 种模式).

        Args:
            content: 案例内容

        Returns:
            True if 任一表格模式匹配
        """
        return has_efficiency_table(content, require_boost_column=True)

    def _score_table_rows(self, data_rows: list[str]) -> float:
        """根据表格行数 + 真实值校验计算额外分数.

        Args:
            data_rows: 表格数据行列表

        Returns:
            0/20/30/50 (有效行 + 真实值) 累加
        """
        valid_rows = sum(1 for row in data_rows if self._validate_row_format(row))
        if valid_rows == 0:
            return 0.0
        score = float(min(valid_rows * 10, 30))
        if self._check_realistic_values(data_rows):
            score += 20.0
        return score

    def _is_table_header(self, line: str) -> bool:
        """判断行是否为表格表头 (含 阶段/总计/指标/Metric/--- 关键字)."""
        return is_table_header(line, include_separator=True)

    def _is_separator_row(self, line: str) -> bool:
        """判断行是否为表格分隔行 (markdown 表格的 |---|)."""
        return is_separator_row(line)

    def _extract_table_rows(self, content: str) -> list[str]:
        """Extract table data rows (orchestrator)."""
        return extract_table_rows(
            content,
            include_header=True,
            skip_separators=True,
            separator_starts_table=True,
        )

    def _validate_row_format(self, row: str) -> bool:
        """Validate table row has expected columns."""
        cols = [c.strip() for c in row.split("|")[1:-1]]
        return len(cols) >= 4

    def _check_realistic_values(self, data_rows: list[str]) -> bool:
        """Check if efficiency values are realistic.

        V2.20 P4-18 拆分: 抽 _parse_row_metrics 收口 3 个 re.search + 数值提取,
        _validate_metric_consistency 收口比值校验.
        V2.20 P4-23 拆分: 抽 _is_valid_total_row 收口行守卫 (>=4 列 + 总计),
        主函数仅遍历 + 委托.
        """
        for row in data_rows:
            metrics = self._extract_total_row_metrics(row)
            if metrics is None:
                continue
            if self._validate_metric_consistency(*metrics):
                return True
        return False

    def _is_valid_total_row(self, row: str) -> bool:
        """判断行是否为有效 '总计' 数据行 (>=4 列 + 含 '总计').

        Args:
            row: markdown 表格行

        Returns:
            True if 有效总计行
        """
        cols = [c.strip() for c in row.split("|")[1:-1]]
        if len(cols) < 4:
            return False
        return "总计" in cols[0]

    def _extract_total_row_metrics(self, row: str) -> tuple[float, float, float] | None:
        """提取总计行的 3 个 metric (t_hours, a_hours, boost_val).

        Args:
            row: markdown 表格行

        Returns:
            (t_hours, a_hours, boost_val) 或 None (非总计行/解析失败)
        """
        if not self._is_valid_total_row(row):
            return None
        cols = [c.strip() for c in row.split("|")[1:-1]]
        return self._parse_row_metrics(cols[1], cols[2], cols[3])

    def _parse_row_metrics(self, traditional: str, ai: str, boost: str) -> tuple[float, float, float] | None:
        """解析表格行 3 列 (traditional_hours, ai_hours, boost_factor).

        Args:
            traditional: 传统耗时字符串
            ai: AI 耗时字符串
            boost: 提升倍数字符串 (如 "3.5x")

        Returns:
            (t_hours, a_hours, boost_val) 或 None (解析失败)
        """
        try:
            return parse_efficiency_values(traditional, ai, boost, support_minutes=False)
        except (ValueError, ZeroDivisionError):
            return None

    def _validate_metric_consistency(self, t_hours: float, a_hours: float, boost_val: float) -> bool:
        """校验 t_hours / a_hours 与 boost_val 偏差是否在容差内.

        Args:
            t_hours: 传统耗时
            a_hours: AI 耗时
            boost_val: 报告的提升倍数

        Returns:
            True if 偏差在 50% (或绝对 0.5) 容差内
        """
        expected = t_hours / a_hours
        return abs(expected - boost_val) < max(0.5, expected * 0.5)
