"""自动修复编排器策略混入（auto_fix 二级拆分真源，见 ADR-101）。

交互确认与批量 PR 两种策略的执行路径；经 self 调用核心混入能力
（_execute_auto / _generate_diff），无独立状态。
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._auto_fix_models import FixAction, FixPlan, FixResult, FixSafetyLevel, FixStrategy


class _OrchestratorStrategiesMixin:
    """编排器策略：交互执行与批量 PR 执行（共享状态与核心方法由核心混入提供）。"""

    safety_level: FixSafetyLevel

    if TYPE_CHECKING:

        def _execute_auto(self, plan: FixPlan, project_root: Path) -> list[FixResult]: ...

        def _generate_diff(self, file_path: Path, actions: list[FixAction]) -> str: ...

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
