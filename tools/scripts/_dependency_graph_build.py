"""依赖图构建/解析域混入：从 SBOM/依赖列表建图、节点与边维护。

消费须从门面 ``tools.scripts.dependency_graph`` 导入组合类；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

from tools.scripts._dependency_graph_models import DependencyNode
from tools.scripts.supply_chain import SBOM, Dependency


class _DependencyGraphBuildMixin:
    """依赖图构建/解析域混入：从 SBOM/依赖列表建图、节点与边维护。（混入，方法体逐字搬移）。"""

    def __init__(self) -> None:
        self.nodes: dict[str, DependencyNode] = {}
        self.edges: list[tuple[str, str]] = []  # (from, to)
        self.root_package: str | None = None

    def build_from_sbom(self, sbom: SBOM) -> None:
        """从 SBOM 构建依赖图.

        V2.20 P4-9 拆分: 复用 _add_node_if_missing (P4-6 抽出) + _add_sbom_relationships,
        主函数 3 段线性: clear → add nodes → add root → add relationships.
        """
        self.nodes.clear()
        self.edges.clear()

        # 添加所有包作为节点
        for dep in sbom.packages:
            self._add_node_if_missing(dep, dep.is_direct)

        # 添加根节点
        root_key = f"ROOT:{sbom.name}:{sbom.version}"
        self.root_package = root_key
        self.nodes[root_key] = DependencyNode(
            name=sbom.name,
            version=sbom.version,
            ecosystem="root",
            is_direct=True,
        )

        # 解析关系
        self._add_sbom_relationships(sbom.relationships)

    def _add_sbom_relationships(self, relationships: list[dict[str, str]]) -> None:
        """解析 SBOM relationships, 添加 DEPENDS_ON 边.

        Args:
            relationships: SBOM relationships 列表
        """
        for rel in relationships:
            rel_type = rel.get("relationshipType", "")
            if rel_type == "DEPENDS_ON":
                from_id = rel.get("spdxElementId", "")
                to_id = rel.get("relatedSpdxElement", "")
                self._add_edge(from_id, to_id)

    def build_from_dependencies(
        self, deps: list[Dependency], root_name: str = "project", root_version: str = "1.0.0"
    ) -> None:
        """从依赖列表构建图 (用于无 SBOM 关系的情况).

        V2.20 P4-6 拆分: 抽 _add_node_if_missing / _process_transitive_dependencies,
        主函数仅负责 root + 遍历 deps.
        """
        self.nodes.clear()
        self.edges.clear()

        # 添加根节点
        root_key = f"ROOT:{root_name}:{root_version}"
        self.root_package = root_key
        self.nodes[root_key] = DependencyNode(
            name=root_name,
            version=root_version,
            ecosystem="root",
            is_direct=True,
        )

        # 添加所有依赖
        for dep in deps:
            key = self._add_node_if_missing(dep, dep.is_direct)
            # 根节点依赖所有直接依赖
            if dep.is_direct:
                self._add_edge(root_key, key)
            # 处理传递依赖
            self._process_transitive_dependencies(dep, key)

    def _add_node_if_missing(self, dep: Dependency, is_direct: bool) -> str:
        """添加节点 (若不存在), 返回节点 key.

        Args:
            dep: 依赖对象
            is_direct: 是否直接依赖

        Returns:
            节点 key
        """
        key = self._node_key(dep.name, dep.version, dep.ecosystem)
        if key not in self.nodes:
            self.nodes[key] = DependencyNode(
                name=dep.name,
                version=dep.version,
                ecosystem=dep.ecosystem,
                license=dep.license,
                is_direct=is_direct,
                vulnerabilities=[v.id for v in dep.vulnerabilities],
            )
        return key

    def _process_transitive_dependencies(self, dep: Dependency, parent_key: str) -> None:
        """处理 dep 的所有传递依赖, 添加节点 + 边.

        Args:
            dep: 父依赖对象
            parent_key: 父节点 key
        """
        for trans_dep in dep.dependencies:
            trans_key = self._add_node_if_missing(trans_dep, is_direct=False)
            self._add_edge(parent_key, trans_key)

    def _node_key(self, name: str, version: str, ecosystem: str) -> str:
        return f"{ecosystem}:{name}:{version}"

    def _add_edge(self, from_id: str, to_id: str) -> None:
        if from_id in self.nodes and to_id in self.nodes:
            self.nodes[from_id].outgoing.add(to_id)
            self.nodes[to_id].incoming.add(from_id)
            self.edges.append((from_id, to_id))
