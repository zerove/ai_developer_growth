"""
Dependency Graph Analysis Module

核心功能:
- 传递依赖解析
- 循环依赖检测
- 依赖树可视化
- 依赖冲突检测
- 影响分析
"""

from __future__ import annotations

import json as json
import logging
from collections import defaultdict as defaultdict
from dataclasses import dataclass as dataclass
from dataclasses import field as field
from pathlib import Path as Path
from typing import Any as Any

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap  # noqa: F401
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._dependency_graph_build import _DependencyGraphBuildMixin  # noqa: E402
from tools.scripts._dependency_graph_detect import _DependencyGraphDetectMixin  # noqa: E402
from tools.scripts._dependency_graph_detect import _strongconnect as _strongconnect  # noqa: E402
from tools.scripts._dependency_graph_detect import _tarjan_scc as _tarjan_scc  # noqa: E402
from tools.scripts._dependency_graph_export import _DependencyGraphExportMixin  # noqa: E402
from tools.scripts._dependency_graph_models import CircularDependency as CircularDependency  # noqa: E402
from tools.scripts._dependency_graph_models import DependencyConflict as DependencyConflict  # noqa: E402
from tools.scripts._dependency_graph_models import DependencyNode as DependencyNode  # noqa: E402
from tools.scripts._dependency_graph_models import ImpactAnalysis as ImpactAnalysis  # noqa: E402
from tools.scripts._dependency_graph_query import _DependencyGraphQueryMixin  # noqa: E402
from tools.scripts.supply_chain import SBOM as SBOM  # noqa: E402
from tools.scripts.supply_chain import Dependency as Dependency  # noqa: E402

logger = logging.getLogger(__name__)

__all__ = [
    "CircularDependency",
    "Dependency",
    "DependencyConflict",
    "DependencyGraph",
    "DependencyNode",
    "ImpactAnalysis",
    "SBOM",
    "analyze_dependency_graph",
    "dataclass",
    "defaultdict",
    "field",
    "json",
    "_strongconnect",
    "_tarjan_scc",
]


# 说明（ADR-104 登记项）：DependencyGraph 组合类在本门面定义以保
# __module__ == "tools.scripts.dependency_graph"；四域混入见 _dependency_graph_* 子模块。
# 直接从子模块导入混入类将缺其他域方法，消费须从本门面导入 DependencyGraph。
class DependencyGraph(
    _DependencyGraphBuildMixin,
    _DependencyGraphDetectMixin,
    _DependencyGraphQueryMixin,
    _DependencyGraphExportMixin,
):
    """依赖图分析器"""


def analyze_dependency_graph(
    project_root: Path,
    sbom: SBOM | None = None,
) -> DependencyGraph:
    """便捷函数: 分析项目依赖图"""
    graph = DependencyGraph()

    if sbom:
        graph.build_from_sbom(sbom)
    else:
        # 尝试从项目生成 SBOM 再构建
        from tools.scripts.supply_chain import SupplyChainScanner

        scanner = SupplyChainScanner()
        sbom = scanner.generate_sbom(project_root)
        graph.build_from_sbom(sbom)

    return graph
