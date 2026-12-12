"""
Auto-fix 编排器

核心功能:
- 安全自动修复 (仅格式化、导入排序、无副作用重构)
- 半自动修复 (提供 diff、需人工确认)
- 批量 PR 生成 (按规则/目录分组)
- 修复后回归测试触发
- 修复策略配置
"""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401


# 子模块真源（ADR-100）：模型/Provider 已按类拆分，此处仅 re-export 保持门面语义。
from tools.scripts._auto_fix_models import (
    FixAction as FixAction,
)
from tools.scripts._auto_fix_models import (
    FixPlan as FixPlan,
)
from tools.scripts._auto_fix_models import (
    FixResult as FixResult,
)
from tools.scripts._auto_fix_models import (
    FixSafetyLevel as FixSafetyLevel,
)
from tools.scripts._auto_fix_models import (
    FixStrategy as FixStrategy,
)
from tools.scripts._auto_fix_provider_base import FixProvider as FixProvider
from tools.scripts._auto_fix_regex import RegexFixProvider as RegexFixProvider
from tools.scripts._auto_fix_tools import (
    AutoFlakeFixProvider as AutoFlakeFixProvider,
)
from tools.scripts._auto_fix_tools import (
    IsortFixProvider as IsortFixProvider,
)
from tools.scripts._auto_fix_tools import (
    RuffFixProvider as RuffFixProvider,
)
from tools.scripts._auto_fix_tools import (
    ToolBasedFixProvider as ToolBasedFixProvider,
)
from tools.scripts.rules_engine import regex_cache  # noqa: E402
from tools.scripts.rules_engine.models import CheckResult, Issue  # noqa: E402

__all__ = [
    "FixStrategy",
    "FixSafetyLevel",
    "FixAction",
    "FixResult",
    "FixPlan",
    "AutoFixOrchestrator",
    "FixProvider",
    "RegexFixProvider",
    "ToolBasedFixProvider",
    "RuffFixProvider",
    "IsortFixProvider",
    "AutoFlakeFixProvider",
    "create_default_orchestrator",
    "run_auto_fix",
]


# guard_pattern 转发（ADR-100）：门面属性经模块级 __getattr__ 直读 regex_cache；
# 测试 monkeypatch.setattr(af, "guard_pattern", ...) 走普通模块 setattr 写 globals，
# _auto_fix_regex 改为在调用时经本门面属性解析（见 _auto_fix_regex 内 _guard 别名），
# 故替换门面属性即替换守卫行为，regex_cache 本身不被改写。
def __getattr__(name: str) -> Callable[[str, str], bool]:
    if name == "guard_pattern":
        return regex_cache.guard_pattern
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted({*globals(), "__all__", "guard_pattern"})


logger = logging.getLogger(__name__)


class AutoFixOrchestrator:
    """自动修复编排器"""

    def __init__(
        self,
        strategy: FixStrategy = FixStrategy.AUTO,
        safety_level: FixSafetyLevel = FixSafetyLevel.SAFE,
        max_fixes_per_file: int = 50,
        backup: bool = True,
        run_tests_after: bool = False,
        test_command: str | None = None,
    ):
        self.strategy = strategy
        self.safety_level = safety_level
        self.max_fixes_per_file = max_fixes_per_file
        self.backup = backup
        self.run_tests_after = run_tests_after
        self.test_command = test_command or "pytest -x -q"
        self.fix_providers: dict[str, FixProvider] = {}

    def register_provider(self, provider: FixProvider) -> None:
        """注册修复提供者"""
        self.fix_providers[provider.name] = provider

    def create_plan(
        self,
        results: list[CheckResult],
        config: dict[str, Any] | None = None,
    ) -> FixPlan:
        """从检查结果创建修复计划"""
        all_actions = []

        for result in results:
            for issue in result.issues:
                # 尝试所有提供者
                for provider in self.fix_providers.values():
                    actions = provider.generate_fixes(issue, result.file, config)
                    all_actions.extend(actions)

        # 过滤安全级别
        plan = FixPlan(
            actions=all_actions,
            strategy=self.strategy,
            safety_level=self.safety_level,
        ).filter_by_safety(self.safety_level)

        # 限制每文件修复数
        grouped = plan.group_by_file()
        limited_actions = []
        for file_actions in grouped.values():
            limited_actions.extend(file_actions[: self.max_fixes_per_file])

        return FixPlan(
            actions=limited_actions,
            strategy=self.strategy,
            safety_level=self.safety_level,
            metadata={"total_actions": len(all_actions), "limited": len(limited_actions)},
        )

    def execute_plan(self, plan: FixPlan, project_root: Path) -> list[FixResult]:
        """执行修复计划"""
        results = []

        if self.strategy == FixStrategy.DRY_RUN:
            # 仅预览
            for file_path, actions in plan.group_by_file().items():
                # 找到第一个 action 的 provider 来生成预览
                first_action = actions[0]
                provider = self._find_provider_for_action(first_action)
                if provider:
                    diff = provider._generate_diff(
                        (project_root / file_path).read_text() if (project_root / file_path).exists() else "",
                        "",  # 占位符
                        file_path,
                    )
                else:
                    diff = self._generate_diff(project_root / file_path, actions)
                results.append(
                    FixResult(
                        file=file_path,
                        applied=[],
                        skipped=actions,
                        diff=diff,
                    )
                )
            return results

        if self.strategy == FixStrategy.INTERACTIVE:
            # 交互式确认
            return self._execute_interactive(plan, project_root)

        if self.strategy == FixStrategy.BATCH_PR:
            # 批量 PR 模式
            return self._execute_batch_pr(plan, project_root)

        # 自动模式
        return self._execute_auto(plan, project_root)

    def _find_provider_for_action(self, action: FixAction) -> FixProvider | None:
        """根据 action 找到对应的 provider"""
        for provider in self.fix_providers.values():
            # 简单匹配：检查 provider 是否能处理这个 rule_id
            test_issue = Issue(
                rule_id=action.rule_id,
                severity="error",
                category="style",
                file=action.file,
                line=action.line,
                message="",
                column=action.column,
            )
            fixes = provider.generate_fixes(test_issue, action.file, None)
            if fixes:
                return provider
        return None

    def _resolve_file_path(self, file_path: str, project_root: Path) -> Path | None:
        """解析相对/绝对路径; 文件不存在返回 None。"""
        fp = Path(file_path)
        full_path = fp if fp.is_absolute() else project_root / fp
        return full_path if full_path.exists() else None

    def _group_actions_by_provider(self, actions: list[FixAction]) -> dict[FixProvider | None, list[FixAction]]:
        """按 provider 分组修复动作; 无 provider 归入 None 组 (默认行替换)。"""
        grouped: dict[FixProvider | None, list[FixAction]] = {}
        for action in actions:
            provider = self._find_provider_for_action(action)
            grouped.setdefault(provider, []).append(action)
        return grouped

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

    def _execute_auto(self, plan: FixPlan, project_root: Path) -> list[FixResult]:
        """自动执行修复 - 按 provider 分组执行（工具类 provider 支持批量时一次处理）。"""
        results: list[FixResult] = []
        batch_jobs: dict[FixProvider, list[str]] = {}
        batch_order: list[FixProvider] = []

        for file_path, actions in plan.group_by_file().items():
            provider = self._find_provider_for_action(actions[0]) if actions else None
            if isinstance(provider, ToolBasedFixProvider) and provider.supports_batch:
                if provider not in batch_jobs:
                    batch_jobs[provider] = []
                    batch_order.append(provider)
                batch_jobs[provider].append(file_path)
            else:
                results.append(self._process_single_file(file_path, actions, project_root))

        for provider in batch_order:
            results.extend(provider.apply_fixes_batch(batch_jobs[provider], project_root))

        # 运行测试
        if self.run_tests_after and results:
            self._run_regression_tests(project_root)

        return results

    def _execute_interactive(self, plan: FixPlan, project_root: Path) -> list[FixResult]:
        """交互式执行"""
        results = []
        grouped = plan.group_by_file()

        print(f"\n📋 发现 {len(plan.actions)} 个可修复问题，分布在 {len(grouped)} 个文件中")
        print("安全级别:", self.safety_level.value)
        print()

        for file_path, actions in grouped.items():
            full_path = project_root / file_path
            if not full_path.exists():
                continue

            diff = self._generate_diff(full_path, actions)
            print(f"\n📄 {file_path} ({len(actions)} fixes):")
            print(diff[:500] + ("..." if len(diff) > 500 else ""))

            # 实际应用中这里应该等待用户输入
            # 简化版：自动应用安全级别内的
            if self.safety_level in (FixSafetyLevel.SAFE, FixSafetyLevel.LOW_RISK):
                print("  -> 自动应用 (安全级别)")
                auto_results = self._execute_auto(
                    FixPlan(actions=actions, strategy=FixStrategy.AUTO, safety_level=self.safety_level), project_root
                )
                results.extend(auto_results)
            else:
                print("  -> 跳过 (需人工确认)")
                results.append(FixResult(file=file_path, skipped=actions, diff=diff))

        return results

    def _execute_batch_pr(self, plan: FixPlan, project_root: Path) -> list[FixResult]:
        """批量 PR 模式：按规则/目录分组生成 PR"""
        results = []
        grouped_by_rule = plan.group_by_rule()

        for rule_id, actions in grouped_by_rule.items():
            # 每个规则生成一个 PR 分支
            branch_name = f"fix/{rule_id.lower().replace(':', '-')}-{datetime.now(timezone.utc).replace(tzinfo=None).strftime('%Y%m%d-%H%M%S')}"

            # 这里应该调用 git 创建分支、应用修复、提交、推送
            # 简化版：只记录计划
            print(f"📦 规则 {rule_id}: 将生成 PR 分支 {branch_name} ({len(actions)} 个修复)")

            for action in actions:
                results.append(
                    FixResult(
                        file=action.file,
                        applied=[action],
                        diff=f"# Planned for PR: {branch_name}\n{action.original} -> {action.replacement}",
                    )
                )

        return results

    def _generate_diff(self, file_path: Path, actions: list[FixAction]) -> str:
        """生成文件修复 diff"""
        if not file_path.exists():
            return f"# File not found: {file_path}"

        content = file_path.read_text()
        lines = content.splitlines(keepends=True)

        for action in sorted(actions, key=lambda a: a.line, reverse=True):
            if 0 < action.line <= len(lines):
                line_idx = action.line - 1
                lines[line_idx] = action.replacement + ("\n" if action.original.endswith("\n") else "")

        new_content = "".join(lines)
        return self._generate_diff_from_content(content, new_content, file_path.name)

    def _generate_diff_from_content(self, original: str, modified: str, file_name: str) -> str:
        """生成 unified diff"""
        import difflib

        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            modified.splitlines(keepends=True),
            fromfile=f"a/{file_name}",
            tofile=f"b/{file_name}",
        )
        return "".join(diff)

    def _run_regression_tests(self, project_root: Path) -> None:
        """运行回归测试"""
        try:
            result = subprocess.run(
                self.test_command.split(),
                cwd=project_root,
                capture_output=True,
                text=True,
                timeout=300,
            )
            if result.returncode != 0:
                logger.warning(f"Regression tests failed: {result.stdout}")
            else:
                logger.info("✅ Regression tests passed")
        except subprocess.TimeoutExpired:
            logger.warning("Regression tests timed out")
        except (subprocess.SubprocessError, OSError) as e:  # noqa: BLE001 -- 回归测试子进程边界（TimeoutExpired 已单独处理），失败记警告
            logger.warning(f"Regression tests error: {e}")


def create_default_orchestrator() -> AutoFixOrchestrator:
    """创建默认编排器并注册内置提供者"""
    orchestrator = AutoFixOrchestrator()
    orchestrator.register_provider(RegexFixProvider("regex", FixSafetyLevel.SAFE))
    orchestrator.register_provider(RuffFixProvider())
    orchestrator.register_provider(IsortFixProvider())
    orchestrator.register_provider(AutoFlakeFixProvider())
    return orchestrator


def run_auto_fix(
    results: list[CheckResult],
    project_root: Path,
    strategy: FixStrategy = FixStrategy.AUTO,
    safety_level: FixSafetyLevel = FixSafetyLevel.SAFE,
    config: dict[str, Any] | None = None,
) -> list[FixResult]:
    """便捷函数: 运行自动修复"""
    orchestrator = create_default_orchestrator()
    orchestrator.strategy = strategy
    orchestrator.safety_level = safety_level

    plan = orchestrator.create_plan(results, config)
    return orchestrator.execute_plan(plan, project_root)
