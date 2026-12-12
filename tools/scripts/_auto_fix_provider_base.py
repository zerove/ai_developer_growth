"""修复提供者基类（auto_fix 拆分真源，见 ADR-100）。

基类不直接调用 `guard_pattern`（守卫在 Regex 子类中），仅保留基类契约。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from tools.scripts.rules_engine.models import Issue

from ._auto_fix_models import FixAction, FixResult, FixSafetyLevel

logger = logging.getLogger(__name__)


class FixProvider:
    """修复提供者基类"""

    def __init__(self, name: str, safety_level: FixSafetyLevel = FixSafetyLevel.SAFE):
        self.name = name
        self.safety_level = safety_level
        self.use_external_tool = False  # 是否需要调用外部工具
        self.tool_command: list[str] | None = None  # 工具命令

    def generate_fixes(
        self,
        issue: Issue,
        file_path: str,
        config: dict[str, Any] | None = None,
    ) -> list[FixAction]:
        """生成修复动作 (子类实现)"""
        raise NotImplementedError

    def apply_fixes(self, file_path: str, actions: list[FixAction], project_root: Path) -> FixResult:
        """应用修复 (默认实现：直接替换行内容)"""
        full_path = project_root / file_path
        if not full_path.exists():
            return FixResult(file=file_path, errors=[f"File not found: {file_path}"])

        content = full_path.read_text()
        lines = content.splitlines(keepends=True)
        applied = []
        skipped = []

        for action in sorted(actions, key=lambda a: a.line, reverse=True):
            if 0 < action.line <= len(lines):
                line_idx = action.line - 1
                if lines[line_idx].rstrip("\n\r") == action.original.rstrip("\n\r"):
                    lines[line_idx] = action.replacement + ("\n" if action.original.endswith("\n") else "")
                    applied.append(action)
                else:
                    skipped.append(action)
            else:
                skipped.append(action)

        new_content = "".join(lines)
        diff = self._generate_diff(content, new_content, file_path)
        full_path.write_text(new_content)

        return FixResult(
            file=file_path,
            applied=applied,
            skipped=skipped,
            diff=diff,
        )

    def apply_fixes_batch(self, file_paths: list[str], project_root: Path) -> list[FixResult]:
        """批量应用修复 (默认实现：退化为逐文件走 apply_fixes)。"""
        return [self.apply_fixes(file_path, [], project_root) for file_path in file_paths]

    def _generate_diff(self, original: str, modified: str, file_name: str) -> str:
        import difflib

        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            modified.splitlines(keepends=True),
            fromfile=f"a/{file_name}",
            tofile=f"b/{file_name}",
        )
        return "".join(diff)
