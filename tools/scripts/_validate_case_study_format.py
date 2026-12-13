"""格式域混入：Markdown 格式与链接检查。

仅组合类（门面 tools.scripts.validate_case_study.CaseStudyValidator）完整；
直接导入本混入将缺其他域方法。方法体自原文件逐字搬移。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._paths import resolve_repo_path
from tools.scripts._validate_case_study_base import _ValidatorStateMixin


class _ValidatorFormatMixin(_ValidatorStateMixin):
    """格式域（见模块 docstring：消费须从门面导入组合类）。"""

    if TYPE_CHECKING:

        def _add_warning(self, msg: str, file: str = "", line: int = 0) -> None: ...

    def _check_format(self, lines: list[str]) -> None:
        """Check markdown formatting."""
        for i, line in enumerate(lines, 1):
            # Check for table alignment
            if "|" in line and "---" in line and not re.match(r"^\|[\s\-\:|]+\|$", line):
                # Header separator row misaligned
                self._add_warning(f"Table separator misaligned at line {i}", "README.md", i)

            # Check for unescaped pipes in code blocks
            if "```" in line:
                pass  # Skip inside code blocks

            # Check for trailing whitespace
            if line.endswith("  ") or line.endswith("\t"):
                self._add_warning(f"Trailing whitespace at line {i}", "README.md", i)

    def _check_links(self, case_path: Path, content: str) -> None:
        """Check wikilinks and external links."""
        # Check wikilinks
        wikilinks = re.findall(r"\[\[([^\]]+)\]\]", content)
        for link in wikilinks:
            # Check if target exists
            target = link.split("|")[0].strip() if "|" in link else link.strip()

            target_path = resolve_repo_path(target)
            if (
                (target.startswith("docs/") or target.startswith("case-studies/") or target.startswith("examples/"))
                and not target_path.exists()
                and not (target_path.with_suffix(".md")).exists()
            ):
                # Try with .md extension also failed
                self._add_warning(f"Broken wikilink: [[{link}]] -> {target_path}", "README.md")
