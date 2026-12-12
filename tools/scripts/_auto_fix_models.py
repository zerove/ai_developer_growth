"""自动修复模型层（auto_fix 拆分真源，见 ADR-100）。

纯数据容器：策略/安全等级枚举与动作/结果/计划 dataclass，不依赖任何 Provider。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class FixStrategy(str, Enum):
    """修复策略"""

    AUTO = "auto"  # 完全自动应用
    INTERACTIVE = "interactive"  # 交互式确认
    DRY_RUN = "dry_run"  # 仅预览
    BATCH_PR = "batch_pr"  # 生成批量 PR


class FixSafetyLevel(str, Enum):
    """修复安全级别"""

    SAFE = "safe"  # 无副作用: 格式化、导入排序、空行调整
    LOW_RISK = "low_risk"  # 低风险: 未使用导入移除、类型注解添加
    MEDIUM_RISK = "medium_risk"  # 中风险: 重命名、重构、逻辑等价变换
    HIGH_RISK = "high_risk"  # 高风险: 逻辑修复、算法变更


@dataclass
class FixAction:
    """单个修复动作"""

    rule_id: str
    file: str
    line: int
    column: int
    original: str
    replacement: str
    safety_level: FixSafetyLevel = FixSafetyLevel.SAFE
    description: str = ""
    confidence: float = 1.0  # 0-1
    errors: list[str] = field(default_factory=list)


@dataclass
class FixResult:
    """修复结果"""

    file: str
    applied: list[FixAction] = field(default_factory=list)
    skipped: list[FixAction] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    diff: str = ""


@dataclass
class FixPlan:
    """修复计划"""

    actions: list[FixAction] = field(default_factory=list)
    strategy: FixStrategy = FixStrategy.AUTO
    safety_level: FixSafetyLevel = FixSafetyLevel.SAFE
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def filter_by_safety(self, max_level: FixSafetyLevel) -> FixPlan:
        """按安全级别过滤"""
        level_order = {
            FixSafetyLevel.SAFE: 0,
            FixSafetyLevel.LOW_RISK: 1,
            FixSafetyLevel.MEDIUM_RISK: 2,
            FixSafetyLevel.HIGH_RISK: 3,
        }
        max_order = level_order[max_level]
        filtered = [a for a in self.actions if level_order.get(a.safety_level, 99) <= max_order]
        return FixPlan(
            actions=filtered,
            strategy=self.strategy,
            safety_level=max_level,
            metadata=self.metadata,
        )

    def group_by_file(self) -> dict[str, list[FixAction]]:
        """按文件分组"""
        groups: dict[str, list[FixAction]] = {}
        for action in self.actions:
            groups.setdefault(action.file, []).append(action)
        return groups

    def group_by_rule(self) -> dict[str, list[FixAction]]:
        """按规则分组"""
        groups: dict[str, list[FixAction]] = {}
        for action in self.actions:
            groups.setdefault(action.rule_id, []).append(action)
        return groups
