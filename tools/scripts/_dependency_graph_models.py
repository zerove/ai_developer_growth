"""依赖图数据模型（拆分自 dependency_graph 门面，类定义逐字搬移）。

消费须从门面 ``tools.scripts.dependency_graph`` 导入；直接从本子模块导入
不保证组合类方法完整性（ADR-104 登记项）。
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = [
    "CircularDependency",
    "DependencyConflict",
    "DependencyNode",
    "ImpactAnalysis",
]


@dataclass
class DependencyNode:
    """依赖图节点"""

    name: str
    version: str
    ecosystem: str
    license: str | None = None
    is_direct: bool = True
    vulnerabilities: list[str] = field(default_factory=list)  # vulnerability IDs
    incoming: set[str] = field(default_factory=set)  # 依赖此包的包
    outgoing: set[str] = field(default_factory=set)  # 此包依赖的包


@dataclass
class CircularDependency:
    """循环依赖"""

    cycle: list[str]  # 包名列表，形成环
    ecosystems: list[str]
    severity: str = "warning"  # warning, error


@dataclass
class DependencyConflict:
    """依赖冲突"""

    package_name: str
    versions: dict[str, list[str]]  # version -> [requiring_packages]
    severity: str = "warning"


@dataclass
class ImpactAnalysis:
    """影响分析结果"""

    package: str
    version: str
    direct_dependents: list[str]  # 直接依赖此包的包
    transitive_dependents: list[str]  # 传递依赖此包的包
    total_affected: int
    critical_path: list[str]  # 关键路径
