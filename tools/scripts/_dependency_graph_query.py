"""依赖图查询/影响分析域混入：传递依赖/依赖者、影响分析、关键路径与依赖树。

消费须从门面 ``tools.scripts.dependency_graph`` 导入组合类；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from tools.scripts._dependency_graph_models import DependencyNode, ImpactAnalysis


class _DependencyGraphQueryMixin:
    """依赖图查询/影响分析域混入：传递依赖/依赖者、影响分析、关键路径与依赖树。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        nodes: dict[str, DependencyNode]
        edges: list[tuple[str, str]]
        root_package: str | None

    def get_transitive_dependencies(self, package_key: str) -> set[str]:
        """获取传递依赖 (所有下游依赖)"""
        visited = set()
        stack = [package_key]

        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            for neighbor in self.nodes[current].outgoing:
                if neighbor not in visited:
                    stack.append(neighbor)

        visited.discard(package_key)
        return visited

    def get_transitive_dependents(self, package_key: str) -> set[str]:
        """获取传递依赖者 (所有上游依赖)"""
        visited = set()
        stack = [package_key]

        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            for neighbor in self.nodes[current].incoming:
                if neighbor not in visited:
                    stack.append(neighbor)

        visited.discard(package_key)
        return visited

    def analyze_impact(self, package_name: str, version: str | None = None) -> list[ImpactAnalysis]:
        """分析升级/移除某包的影响"""
        results = []

        for node_id, node in self.nodes.items():
            if node.name == package_name and (version is None or node.version == version):
                direct = list(node.incoming)
                transitive = self.get_transitive_dependents(node_id)

                # 计算关键路径 (从根节点到此包的最短路径)
                critical_path = self._find_critical_path(node_id)

                results.append(
                    ImpactAnalysis(
                        package=package_name,
                        version=node.version,
                        direct_dependents=direct,
                        transitive_dependents=list(transitive),
                        total_affected=len(direct) + len(transitive),
                        critical_path=critical_path,
                    )
                )

        return results

    def _find_critical_path(self, target_id: str) -> list[str]:
        """从根节点找到目标节点的最短路径.

        V2.20 P4-7 拆分: 抽 _bfs_to_target 收口 BFS 核心循环,
        主函数仅负责 root 守卫 + 委托.
        """
        if not self.root_package or self.root_package not in self.nodes:
            return []
        root = self.root_package
        assert root is not None  # narrow type for mypy
        return self._bfs_to_target(root, target_id)

    def _bfs_to_target(self, root: str, target_id: str) -> list[str]:
        """BFS 寻找从 root 到 target 的最短路径.

        Args:
            root: 起始根节点 (调用前应已 non-None 检查)
            target_id: 目标节点 ID

        Returns:
            路径节点列表 (含首尾), 未找到返 []
        """
        from collections import deque

        queue: deque[tuple[str, list[str]]] = deque([(root, [root])])
        visited = {root}

        while queue:
            current, path = queue.popleft()
            if current == target_id:
                return path
            for neighbor in self.nodes[current].outgoing:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))

        return []

    def get_dependency_tree(self, package_key: str | None = None, max_depth: int = -1) -> dict[str, Any]:
        """获取依赖树 (用于可视化)"""
        if package_key is None:
            package_key = self.root_package

        if package_key is None:
            return {}

        def build_tree(node_id: str, depth: int) -> dict[str, Any]:
            if max_depth >= 0 and depth > max_depth:
                return {"name": self.nodes[node_id].name, "truncated": True}

            node = self.nodes[node_id]
            return {
                "key": node_id,
                "name": node.name,
                "version": node.version,
                "ecosystem": node.ecosystem,
                "license": node.license,
                "is_direct": node.is_direct,
                "vulnerabilities": node.vulnerabilities,
                "children": [build_tree(child, depth + 1) for child in sorted(node.outgoing)],
            }

        return build_tree(package_key, 0)
