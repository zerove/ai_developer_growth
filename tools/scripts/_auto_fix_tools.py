"""工具型修复提供者（auto_fix 拆分真源，见 ADR-100）。"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from tools.scripts.rules_engine.models import Issue

from ._auto_fix_models import FixAction, FixResult, FixSafetyLevel
from ._auto_fix_provider_base import FixProvider

logger = logging.getLogger(__name__)


class ToolBasedFixProvider(FixProvider):
    """基于外部工具的修复提供者 (ruff, isort, autoflake 等)"""

    supports_batch: bool = False  # 是否支持一次批量调用外部工具

    def __init__(self, name: str, safety_level: FixSafetyLevel, tool_command: list[str]):
        super().__init__(name, safety_level)
        self.use_external_tool = True
        self.tool_command: list[str] = tool_command

    def generate_fixes(
        self,
        issue: Issue,
        file_path: str,
        config: dict[str, Any] | None = None,
    ) -> list[FixAction]:
        # 返回标记，实际修复由 apply_fixes 通过运行工具完成
        return [
            FixAction(
                rule_id=issue.rule_id,
                file=file_path,
                line=issue.line,
                column=issue.column,
                original="",  # 占位符，实际由工具处理
                replacement="",  # 占位符
                safety_level=self.safety_level,
                description=f"{self.name} auto-fix for {issue.rule_id}",
                confidence=0.9,
            )
        ]

    def _run_tool(self, full_path: Path) -> tuple[bool, str]:
        """运行外部工具; 返回 (是否成功, 错误消息)。"""
        import subprocess

        cmd = self.tool_command + [str(full_path)]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return False, "Tool timed out"
        except Exception as e:  # noqa: BLE001 - 工具异常统一转为错误消息
            return False, f"Tool error: {e}"

        if result.returncode != 0 and "error" in result.stderr.lower():
            return False, f"Tool failed: {result.stderr}"
        return True, ""

    def _run_tool_batch(self, full_paths: list[Path]) -> tuple[bool, str]:
        """批量运行外部工具; 一次 subprocess 调用处理多个文件; 返回 (是否成功, 错误消息)。"""
        import subprocess

        cmd = self.tool_command + [str(p) for p in full_paths]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return False, "Tool timed out"
        except Exception as e:  # noqa: BLE001 - 工具异常统一转为错误消息
            return False, f"Tool error: {e}"

        if result.returncode != 0 and "error" in result.stderr.lower():
            return False, f"Tool failed: {result.stderr}"
        return True, ""

    def apply_fixes(self, file_path: str, actions: list[FixAction], project_root: Path) -> FixResult:
        """运行外部工具修复文件"""
        full_path = project_root / file_path
        if not full_path.exists():
            return FixResult(file=file_path, errors=[f"File not found: {file_path}"])

        # 备份
        backup_path = full_path.with_suffix(full_path.suffix + ".bak")
        backup_path.write_text(full_path.read_text())

        ok, error = self._run_tool(full_path)
        if not ok:
            # 恢复备份
            full_path.write_text(backup_path.read_text())
            return FixResult(file=file_path, applied=[], skipped=actions, errors=[error])

        # 生成 diff
        original_content = backup_path.read_text()
        new_content = full_path.read_text()
        diff = self._generate_diff(original_content, new_content, file_path)

        return FixResult(file=file_path, applied=actions, skipped=[], diff=diff)


class RuffFixProvider(ToolBasedFixProvider):
    """Ruff 修复提供者 (格式化、导入排序、安全重构)"""

    def __init__(self) -> None:
        super().__init__("ruff", FixSafetyLevel.SAFE, [sys.executable, "-m", "ruff", "check", "--fix"])

    def generate_fixes(
        self,
        issue: Issue,
        file_path: str,
        config: dict[str, Any] | None = None,
    ) -> list[FixAction]:
        if issue.rule_id.startswith(
            ("E", "W", "F", "I", "UP", "B", "C4", "SIM", "TID", "PTH", "ERA", "RET", "ARG", "PL", "TRY", "NPY", "RUF")
        ):
            return [
                FixAction(
                    rule_id=issue.rule_id,
                    file=file_path,
                    line=issue.line,
                    column=issue.column,
                    original="",
                    replacement="",
                    safety_level=FixSafetyLevel.SAFE,
                    description=f"Ruff auto-fix for {issue.rule_id}",
                    confidence=0.9,
                )
            ]
        return []


class IsortFixProvider(ToolBasedFixProvider):
    """isort 导入排序修复"""

    def __init__(self) -> None:
        super().__init__("isort", FixSafetyLevel.SAFE, ["isort"])

    def generate_fixes(
        self,
        issue: Issue,
        file_path: str,
        config: dict[str, Any] | None = None,
    ) -> list[FixAction]:
        if issue.rule_id in ("I001", "I002", "I003", "I004", "I005"):
            return [
                FixAction(
                    rule_id=issue.rule_id,
                    file=file_path,
                    line=issue.line,
                    column=issue.column,
                    original="",
                    replacement="",
                    safety_level=FixSafetyLevel.SAFE,
                    description="Sort imports with isort",
                    confidence=0.95,
                )
            ]
        return []


class AutoFlakeFixProvider(ToolBasedFixProvider):
    """autoflake 移除未使用导入"""

    def __init__(self) -> None:
        super().__init__(
            "autoflake", FixSafetyLevel.LOW_RISK, ["autoflake", "--remove-all-unused-imports", "--in-place"]
        )
        self.supports_batch = True

    def generate_fixes(
        self,
        issue: Issue,
        file_path: str,
        config: dict[str, Any] | None = None,
    ) -> list[FixAction]:
        if issue.rule_id in ("F401", "F811", "F841"):
            return [
                FixAction(
                    rule_id=issue.rule_id,
                    file=file_path,
                    line=issue.line,
                    column=issue.column,
                    original="",
                    replacement="",
                    safety_level=FixSafetyLevel.LOW_RISK,
                    description="Remove unused imports with autoflake",
                    confidence=0.85,
                )
            ]
        return []

    def apply_fixes_batch(self, file_paths: list[str], project_root: Path) -> list[FixResult]:
        """批量运行 autoflake 修复多个文件（单次 subprocess 调用）。"""
        results: list[FixResult] = []
        targets: list[tuple[str, Path, Path]] = []
        missing: list[str] = []

        for file_path in file_paths:
            full_path = project_root / file_path
            if not full_path.exists():
                missing.append(file_path)
                continue
            backup_path = full_path.with_suffix(full_path.suffix + ".bak")
            backup_path.write_text(full_path.read_text())
            targets.append((file_path, full_path, backup_path))

        if targets:
            ok, error = self._run_tool_batch([p for _, p, _ in targets])
            if not ok:
                # 失败：全部回滚
                for _, full_path, backup_path in targets:
                    full_path.write_text(backup_path.read_text())
                results.extend(FixResult(file=fp, applied=[], skipped=[], errors=[error]) for fp, _, _ in targets)
            else:
                for file_path, full_path, backup_path in targets:
                    original_content = backup_path.read_text()
                    new_content = full_path.read_text()
                    diff = self._generate_diff(original_content, new_content, file_path)
                    results.append(FixResult(file=file_path, applied=[], skipped=[], errors=[], diff=diff))

        results.extend(FixResult(file=fp, errors=[f"File not found: {fp}"]) for fp in missing)
        return results
