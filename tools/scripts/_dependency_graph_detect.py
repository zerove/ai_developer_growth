"""依赖图冲突与循环检测域混入：Tarjan SCC、版本冲突分组与结果构造。

消费须从门面 ``tools.scripts.dependency_graph`` 导入组合类；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from tools.scripts._dependency_graph_models import CircularDependency, DependencyConflict, DependencyNode


class _DependencyGraphDetectMixin:
    """依赖图冲突与循环检测域混入：Tarjan SCC、版本冲突分组与结果构造。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        nodes: dict[str, DependencyNode]
        edges: list[tuple[str, str]]
        root_package: str | None

    def detect_circular_dependencies(self) -> list[CircularDependency]:
        """检测循环依赖 (使用 Tarjan 算法).

        V2.20 P4-10 拆分: 抽 _run_tarjan_scc 收口 Tarjan 核心 + _convert_cycles_to_result
        收口 CircularDependency 构造, 主函数 1 行委托.
        """
        cycles = self._run_tarjan_scc()
        return self._convert_cycles_to_result(cycles)

    def _run_tarjan_scc(self) -> list[list[str]]:
        """Tarjan SCC 算法找出所有长度 > 1 的强连通分量.

        Note:
            核心算法已抽到模块级 `_tarjan_scc` / `_strongconnect` 以降低圈复杂度.

        Returns:
            循环列表 (每个循环为节点 ID 列表)
        """
        return _tarjan_scc(self.nodes)

    def _convert_cycles_to_result(self, cycles: list[list[str]]) -> list[CircularDependency]:
        """将 SCC 循环转换为 CircularDependency 对象列表.

        Args:
            cycles: Tarjan 返回的循环列表

        Returns:
            CircularDependency 对象列表 (按 ecosystem 分类 + severity 标记)
        """
        result: list[CircularDependency] = []
        for cycle in cycles:
            ecosystems = list({self.nodes[n].ecosystem for n in cycle})
            result.append(
                CircularDependency(
                    cycle=cycle,
                    ecosystems=ecosystems,
                    severity="error" if len(cycle) <= 3 else "warning",
                )
            )
        return result

    def detect_conflicts(self) -> list[DependencyConflict]:
        """检测依赖版本冲突.

        V2.20 P4-11 拆分: 抽 _group_by_name_and_version 收口分组 + _convert_groups_to_conflicts
        收口冲突构造, 主函数 1 行委托.
        """
        by_name = self._group_by_name_and_version()
        return self._convert_groups_to_conflicts(by_name)

    def _group_by_name_and_version(self) -> dict[str, dict[str, list[str]]]:
        """按包名+版本分组节点 ID (排除 root).

        Returns:
            {pkg_name: {version: [node_id, ...]}}
        """
        by_name: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        for node_id, node in self.nodes.items():
            if node_id.startswith("ROOT:"):
                continue
            by_name[node.name][node.version].append(node_id)
        return by_name

    def _convert_groups_to_conflicts(self, by_name: dict[str, dict[str, list[str]]]) -> list[DependencyConflict]:
        """将多版本分组转换为 DependencyConflict 列表.

        Args:
            by_name: {pkg_name: {version: [node_id, ...]}}

        Returns:
            冲突列表 (仅含多版本包)
        """
        conflicts: list[DependencyConflict] = []
        for pkg_name, versions in by_name.items():
            if len(versions) > 1:
                conflicts.append(
                    DependencyConflict(
                        package_name=pkg_name,
                        versions=dict(versions),
                        severity="error" if len(versions) > 2 else "warning",
                    )
                )
        return conflicts


def _tarjan_scc(nodes: dict[str, DependencyNode]) -> list[list[str]]:
    """模块级 Tarjan SCC 实现, 避免嵌套函数复杂度.

    Args:
        nodes: 依赖图节点字典

    Returns:
        长度 > 1 的 SCC 列表
    """
    index_bucket: list[int] = [0]
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    lowlinks: dict[str, int] = {}
    cycles: list[list[str]] = []

    for node_id in nodes:
        if node_id not in indices:
            _strongconnect(node_id, nodes, indices, lowlinks, stack, on_stack, index_bucket, cycles)

    return cycles


def _strongconnect(
    node_id: str,
    nodes: dict[str, DependencyNode],
    indices: dict[str, int],
    lowlinks: dict[str, int],
    stack: list[str],
    on_stack: set[str],
    index_bucket: list[int],
    cycles: list[list[str]],
) -> None:
    """Tarjan 强连通分量搜索子过程 (模块级, 递归).

    Args:
        node_id: 当前节点
        nodes: 依赖图节点字典
        indices: 节点 -> 发现顺序
        lowlinks: 节点 -> 可达最小发现顺序
        stack: SCC 候选栈
        on_stack: 栈内节点集合
        index_bucket: 循环计数器 (list 包装以支持递归内修改)
        cycles: 收集到的长度 > 1 的强连通分量
    """
    indices[node_id] = index_bucket[0]
    lowlinks[node_id] = index_bucket[0]
    index_bucket[0] += 1
    stack.append(node_id)
    on_stack.add(node_id)

    for neighbor in nodes[node_id].outgoing:
        if neighbor not in indices:
            _strongconnect(neighbor, nodes, indices, lowlinks, stack, on_stack, index_bucket, cycles)
            lowlinks[node_id] = min(lowlinks[node_id], lowlinks[neighbor])
        elif neighbor in on_stack:
            lowlinks[node_id] = min(lowlinks[node_id], indices[neighbor])

    if lowlinks[node_id] == indices[node_id]:
        # 找到一个强连通分量
        scc: list[str] = []
        while True:
            w = stack.pop()
            on_stack.remove(w)
            scc.append(w)
            if w == node_id:
                break
        if len(scc) > 1:
            cycles.append(scc)
