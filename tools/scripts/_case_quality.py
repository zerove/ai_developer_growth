"""Case study quality analysis core: QualityMetrics + CaseStudyQualityAnalyzer.

ADR-106 拆分（沿 ADR-101/104 mixin 先例）：门面只定义组合类并再导出两类，
方法体按域逐字迁入同目录 _case_quality_* 子模块混入，三类模式属性真源仅存
_case_quality_authenticity 混入一处，QualityMetrics 真源仅存
_case_quality_models 一处。消费须从本门面导入 CaseStudyQualityAnalyzer；
直接从子模块导入混入类将缺其余域方法。原文件顶层导入名（re/dataclass/
field/Path/Any、_case_study_common 七函数、REPO_ROOT）同 ADR-105 决策 7
口径一并再导出保原可达面。
"""

import re as re
from dataclasses import dataclass as dataclass
from dataclasses import field as field
from pathlib import Path as Path
from typing import Any as Any

from tools.scripts._case_quality_authenticity import _CaseQualityAuthenticityMixin
from tools.scripts._case_quality_core import _CaseQualityCoreMixin
from tools.scripts._case_quality_efficiency import _CaseQualityEfficiencyMixin
from tools.scripts._case_quality_insights import _CaseQualityInsightsMixin
from tools.scripts._case_quality_models import QualityMetrics as QualityMetrics
from tools.scripts._case_quality_report import _CaseQualityReportMixin
from tools.scripts._case_study_common import extract_insights_section as extract_insights_section
from tools.scripts._case_study_common import extract_numbered_insights as extract_numbered_insights
from tools.scripts._case_study_common import extract_table_rows as extract_table_rows
from tools.scripts._case_study_common import has_efficiency_table as has_efficiency_table
from tools.scripts._case_study_common import is_separator_row as is_separator_row
from tools.scripts._case_study_common import is_table_header as is_table_header
from tools.scripts._case_study_common import parse_efficiency_values as parse_efficiency_values
from tools.scripts._paths import REPO_ROOT as REPO_ROOT

__all__ = [
    "QualityMetrics",
    "CaseStudyQualityAnalyzer",
    "extract_insights_section",
    "extract_numbered_insights",
    "extract_table_rows",
    "has_efficiency_table",
    "is_separator_row",
    "is_table_header",
    "parse_efficiency_values",
    "re",
    "dataclass",
    "field",
    "Path",
    "Any",
    "REPO_ROOT",
]


class CaseStudyQualityAnalyzer(
    _CaseQualityCoreMixin,
    _CaseQualityAuthenticityMixin,
    _CaseQualityEfficiencyMixin,
    _CaseQualityInsightsMixin,
    _CaseQualityReportMixin,
):
    """Analyzes case study quality beyond structure."""
