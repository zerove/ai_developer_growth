"""自动修复编排器文件处理混入（auto_fix 二级拆分补遗，见 ADR-102）。

单文件处理、逐行替换与 provider 方式修复；经 self 调用核心混入的
分组与 diff 能力（_group_actions_by_provider / _generate_diff_from_content），
无独立状态（backup 由核心 __init__ 建立）。
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._auto_fix_models import FixAction, FixResult
from tools.scripts._auto_fix_provider_base import FixProvider


class _OrchestratorApplyMixin:
    """编排器应用：单文件修复动作的落地（行替换与 provider 委托）。"""

    backup: bool

    if TYPE_CHECKING:

        def _group_actions_by_provider(self, actions: list[FixAction]) -> dict[FixProvider | None, list[FixAction]]: ...

        def _generate_diff_from_content(self, original: str, modified: str, file_name: str) -> str: ...

    def _resolve_file_path(self, file_path: str, project_root: Path) -> Path | None:
        """解析相对/绝对路径; 文件不存在返回 None。"""
        fp = Path(file_path)
        full_path = fp if fp.is_absolute() else project_root / fp
        return full_path if full_path.exists() else None

    def _apply_line_replacements(
        self,
        full_path: Path,
        file_path: str,
        actions: list[FixAction],
        applied: list[FixAction],
        skipped: list[FixAction],
    ) -> str:
        """默认修复方式: 逐行替换 (倒序避免行号偏移), 返回 diff。"""
        content = full_path.read_text()
        lines = content.splitlines(keepends=True)
        for action in sorted(actions, key=lambda a: a.line, reverse=True):
            if not 0 < action.line <= len(lines):
                skipped.append(action)
                action.errors.append(f"Line out of range: {action.line}")
                continue
            line_idx = action.line - 1
            if lines[line_idx].rstrip("\n\r") == action.original.rstrip("\n\r"):
                lines[line_idx] = action.replacement + ("\n" if action.original.endswith("\n") else "")
                applied.append(action)
            else:
                skipped.append(action)
                action.errors.append(f"Line content mismatch at {file_path}:{action.line}")
        new_content = "".join(lines)
        full_path.write_text(new_content)
        if applied:
            return self._generate_diff_from_content(content, new_content, file_path)
        return ""

    def _apply_via_provider(
        self,
        provider: FixProvider,
        full_path: Path,
        file_path: str,
        actions: list[FixAction],
        applied: list[FixAction],
        skipped: list[FixAction],
        errors: list[str],
        project_root: Path,
    ) -> str:
        """provider 方式修复, 返回 diff。"""
        if self.backup:
            backup_path = full_path.with_suffix(full_path.suffix + ".bak")
            backup_path.write_text(full_path.read_text())
        result = provider.apply_fixes(file_path, actions, project_root)
        applied.extend(result.applied)
        skipped.extend(result.skipped)
        errors.extend(result.errors)
        return result.diff or ""

    def _process_single_file(self, file_path: str, actions: list[FixAction], project_root: Path) -> FixResult:
        """处理单个文件的全部修复动作。"""
        full_path = self._resolve_file_path(file_path, project_root)
        if full_path is None:
            return FixResult(file=file_path, errors=[f"File not found: {file_path}"])

        applied: list[FixAction] = []
        skipped: list[FixAction] = []
        errors: list[str] = []
        diff = ""

        for provider, provider_actions in self._group_actions_by_provider(actions).items():
            if provider is None:
                diff = self._apply_line_replacements(full_path, file_path, provider_actions, applied, skipped) or diff
            else:
                d = self._apply_via_provider(
                    provider, full_path, file_path, provider_actions, applied, skipped, errors, project_root
                )
                diff = d or diff

        return FixResult(file=file_path, applied=applied, skipped=skipped, errors=errors, diff=diff)
