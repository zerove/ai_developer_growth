"""结构域混入：类常量、validate 入口协调、章节/表格存在性与阶段检查。

仅组合类（门面 tools.scripts.validate_case_study.CaseStudyValidator）完整；
直接导入本混入将缺其他域方法。方法体自原文件逐字搬移。
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._case_study_results import ValidationResult
from tools.scripts._validate_case_study_base import _ValidatorStateMixin

if TYPE_CHECKING:
    pass


class _ValidatorStructureMixin(_ValidatorStateMixin):
    """结构域（见模块 docstring：消费须从门面导入组合类）。"""

    if TYPE_CHECKING:

        def _add_error(self, msg: str, file: str = "", line: int = 0) -> None: ...
        def _add_warning(self, msg: str, file: str = "", line: int = 0) -> None: ...
        def _add_new_submission_warning(self, msg: str, file: str = "", line: int = 0) -> None: ...
        def _check_efficiency_table(self, content: str) -> None: ...
        def _check_insights(self, content: str) -> None: ...
        def _check_applicability(self, content: str) -> None: ...
        def _check_deliverables(self, content: str) -> None: ...
        def _check_submission_checklist(self, content: str) -> None: ...
        def _check_format(self, lines: list[str]) -> None: ...
        def _check_links(self, case_path: Path, content: str) -> None: ...

    REQUIRED_SECTIONS_ALT = {
        "背景与挑战": [
            "## 背景与挑战",
            "## 项目背景",
            "## 项目背景与挑战",
            "## 背景",
            "## 📋 场景背景",
            "## 场景背景",
            "## 📋 场景背景",
        ],
        "AI 协作过程": [
            "## AI 协作过程",
            "## 1. 需求阶段",
            "## 需求阶段",
            "## 1. 需求阶段",
            "## 1. 需求阶段",
            "## ⚡ AI 协作过程",
            "## 过程",
            "## AI 协作流程",
        ],
        "效率对比数据": [
            "## 效率对比数据",
            "## 效率提升分析",
            "## 效率对比",
            "## 效率对比表",
            "## 📈 效率提升",
            "## 效率提升",
            "## 对比",
            "## 📈 效率提升",
        ],
        "关键洞察": [
            "## 关键洞察",
            "## 关键洞察与反思",
            "## 关键洞察与总结",
            "## 💡 关键洞察",
            "## 关键技术决策",
            "## 洞察",
            "## 💡 关键洞察",
        ],
        "适用场景": [
            "## 适用场景",
            "## 适用场景与建议",
            "## 🎯 适用场景",
            "## 适用场景",
        ],
        "交付物清单": ["## 交付物清单", "## 交付物", "## 交付清单"],
        "提交前检查": ["## 提交前检查", "## 提交清单", "## ✅ 提交前检查"],
    }
    LEGACY_SECTIONS = {
        "项目背景": ["## 项目背景", "## 背景"],
        "需求阶段": ["## 1. 需求阶段", "## 需求阶段"],
        "设计阶段": ["## 2. 设计阶段", "## 设计阶段"],
        "实现阶段": ["## 3. 实现阶段", "## 编码阶段", "## 实现阶段"],
        "优化交付": ["## 4. 优化阶段", "## 优化阶段", "## 交付阶段"],
    }
    REQUIRED_TABLES = [
        "效率对比数据",
        "交付物清单",
    ]
    PHASE_KEYWORDS = [
        "阶段 1",
        "阶段 2",
        "阶段 3",
        "阶段 4",
        "需求",
        "架构",
        "编码",
        "优化",
        "1. 需求",
        "2. 设计",
        "3. 实现",
        "4. 优化",
        "Phase 1",
        "Phase 2",
        "Phase 3",
        "Phase 4",
        "AI 协作",
        "人",
        "AI",
    ]

    def validate(self, case_path: Path) -> list[ValidationResult]:
        """Run all validation checks on a case study."""
        self.results = []

        # Support both flat .md and directory with README.md
        readme_path = case_path
        if case_path.is_dir():
            readme_path = case_path / "README.md"

        if not readme_path.exists():
            self._add_error("Missing README.md or case study file", str(case_path))
            return self.results

        content = readme_path.read_text(encoding="utf-8")
        lines = content.split("\n")

        self._check_sections(content)
        self._check_tables(content)
        self._check_phases(content)
        self._check_efficiency_table(content)
        self._check_insights(content)
        self._check_applicability(content)
        self._check_deliverables(content)
        self._check_submission_checklist(content)
        self._check_format(lines)
        self._check_links(case_path, content)

        return self.results

    def _check_sections(self, content: str) -> None:
        """Verify all required sections exist (V2.21 P5-18 拆分: 抽 _has_legacy_section + _report_legacy_or_missing)."""
        for section_name, alt_headers in self.REQUIRED_SECTIONS_ALT.items():
            found = any(alt in content for alt in alt_headers)
            if found:
                continue
            self._report_legacy_or_missing(content, section_name, alt_headers)

    def _has_legacy_section(self, content: str) -> bool:
        """检查 LEGACY_SECTIONS 中是否任一 alt 在 content 中 (模块级 helper).

        Args:
            content: 文档内容

        Returns:
            是否存在 legacy section
        """
        for legacy_headers in self.LEGACY_SECTIONS.values():
            for legacy_alt in legacy_headers:
                if legacy_alt in content:
                    return True
        return False

    def _report_legacy_or_missing(self, content: str, section_name: str, alt_headers: list[str]) -> None:
        """根据 legacy 检测结果报告 error/warning (模块级 helper).

        Args:
            content: 文档内容
            section_name: 当前必填 section 名
            alt_headers: 候选 alt headers
        """
        if self._has_legacy_section(content):
            msg = f"Using legacy section format: {section_name} (consider updating to new format)"
            if self.strict:
                self._add_error(msg)
            else:
                self._add_warning(msg)
        else:
            self._add_error(f"Missing required section: {section_name} (tried: {', '.join(alt_headers)})")

    def _check_tables(self, content: str) -> None:
        """Verify required tables exist."""
        for table in self.REQUIRED_TABLES:
            if table not in content:
                self._add_new_submission_warning(
                    f"Missing recommended table: {table} (required for new submissions)",
                    "README.md",
                )

    def _check_phases(self, content: str) -> None:
        """Verify AI collaboration phases are documented."""
        found_phases = 0
        for kw in self.PHASE_KEYWORDS:
            if kw in content:
                found_phases += 1

        if found_phases < 3:
            self._add_warning(
                f"Only {found_phases}/8 phase keywords found. Consider documenting all 4 phases explicitly.",
                "README.md",
            )

        # Check for AI/Person role separation - more flexible
        role_indicators = [
            "人",
            "AI",
            "Human",
            "human",
            "人工",
            "人类",
            "协作",
            "角色",
            "Role",
            "role",
        ]
        has_role_separation = any(indicator in content for indicator in role_indicators)

        if not has_role_separation:
            self._add_warning(
                "No clear role separation in collaboration process. Consider documenting what human did vs what AI did.",
                "README.md",
            )
