"""Build and analyze module dependency graphs from source code imports.

Usage:
    from tools.scripts.rules_engine.arch import DependencyGraph

    graph = DependencyGraph()
    issues = graph.analyze_directory(Path("src/"))
    for issue in issues:
        print(f"{issue.severity}: {issue.message}")

## import 必须解析到真实模块（架构守卫修复）

旧实现把 import 说明符（如 ``services.billing`` / ``./helper``）**原样**当作
图节点写入, 而图节点是**文件相对路径**（``services/billing.py``）。两者永不相等,
于是:

- 边的终点不是图节点 → 循环依赖检测**永远不可能命中**（静默假绿灯）;
- hub 统计把标准库/第三方依赖也计入 → 阈值失真。

现改为: 先建立"模块路径 → 文件"的索引, 再把每条 import 说明符解析到树内模块;
解析不到 (标准库/第三方) 的不建边 —— 图因此只表达**项目内部**依赖。
Python 用 ``ast`` 精确取 import (不受 docstring/注释里的示例代码干扰),
其余语言用正则。
"""

from __future__ import annotations

from ._arch_dep_graph_graph import DependencyGraph as DependencyGraph
from ._arch_dep_graph_models import ANALYZED_LANGUAGES as ANALYZED_LANGUAGES
from ._arch_dep_graph_models import IMPORT_PATTERNS as IMPORT_PATTERNS
from ._arch_dep_graph_models import LANGUAGE_EXTS as LANGUAGE_EXTS
from ._arch_dep_graph_models import ArchitectureSettings as ArchitectureSettings
from ._arch_dep_graph_models import DependencyIssue as DependencyIssue
from ._dependency_graph_helpers import CycleExemption as CycleExemption
from ._dependency_graph_helpers import _is_exempted_cycle as _is_exempted_cycle
from ._dependency_graph_helpers import _parse_cycle_exemptions as _parse_cycle_exemptions

DependencyIssue.__module__ = __name__
ArchitectureSettings.__module__ = __name__
DependencyGraph.__module__ = __name__

__all__ = [
    "ANALYZED_LANGUAGES",
    "IMPORT_PATTERNS",
    "LANGUAGE_EXTS",
    "ArchitectureSettings",
    "CycleExemption",
    "DependencyGraph",
    "DependencyIssue",
]
