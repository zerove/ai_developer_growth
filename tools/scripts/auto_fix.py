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

import logging  # noqa: F401 -- 门面 logger 与模块引用保留（ADR-101 patch 面）
import subprocess  # noqa: F401 -- 门面 patch 面（tools.scripts.auto_fix.subprocess.run，见 ADR-101）保留模块引用
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

subprocess: ModuleType = subprocess  # noqa: F811 -- 同名显式导出（ADR-101），供子模块经门面解析且类型检查可见；精确类型避免 Any 误报（ADR-102）

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401


# 子模块真源（ADR-100/101）：模型/Provider/编排器混入已按类拆分，此处仅 re-export 保持门面语义。
from tools.scripts._auto_fix_models import (  # noqa: E402
    FixAction as FixAction,
)
from tools.scripts._auto_fix_models import (  # noqa: E402
    FixPlan as FixPlan,
)
from tools.scripts._auto_fix_models import (  # noqa: E402
    FixResult as FixResult,
)
from tools.scripts._auto_fix_models import (  # noqa: E402
    FixSafetyLevel as FixSafetyLevel,
)
from tools.scripts._auto_fix_models import (  # noqa: E402
    FixStrategy as FixStrategy,
)
from tools.scripts._auto_fix_orchestrator_apply import _OrchestratorApplyMixin  # noqa: E402
from tools.scripts._auto_fix_orchestrator_core import _OrchestratorCoreMixin  # noqa: E402
from tools.scripts._auto_fix_orchestrator_strategies import _OrchestratorStrategiesMixin  # noqa: E402
from tools.scripts._auto_fix_provider_base import FixProvider as FixProvider  # noqa: E402
from tools.scripts._auto_fix_regex import RegexFixProvider as RegexFixProvider  # noqa: E402
from tools.scripts._auto_fix_tools import (  # noqa: E402
    AutoFlakeFixProvider as AutoFlakeFixProvider,
)
from tools.scripts._auto_fix_tools import (  # noqa: E402
    IsortFixProvider as IsortFixProvider,
)
from tools.scripts._auto_fix_tools import (  # noqa: E402
    RuffFixProvider as RuffFixProvider,
)
from tools.scripts._auto_fix_tools import (  # noqa: E402
    ToolBasedFixProvider as ToolBasedFixProvider,
)
from tools.scripts.rules_engine import regex_cache  # noqa: E402
from tools.scripts.rules_engine.models import CheckResult  # noqa: E402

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
# _auto_fix_regex 改为在调用时经 _resolve_guard 解析本门面属性（见该模块），
# 故替换门面属性即替换守卫行为，regex_cache 本身不被改写。
def __getattr__(name: str) -> Callable[[str, str], bool]:
    if name == "guard_pattern":
        return regex_cache.guard_pattern
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted({*globals(), "__all__", "guard_pattern"})


logger = logging.getLogger(__name__)


class AutoFixOrchestrator(_OrchestratorCoreMixin, _OrchestratorApplyMixin, _OrchestratorStrategiesMixin):
    """自动修复编排器（组合核心与策略混入，见 ADR-101）。"""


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
