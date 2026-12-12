"""依赖图导出域混入：Graphviz/Mermaid/JSON 导出与渲染。

消费须从门面 ``tools.scripts.dependency_graph`` 导入组合类；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._dependency_graph_models import DependencyNode


class _DependencyGraphExportMixin:
    """依赖图导出域混入：Graphviz/Mermaid/JSON 导出与渲染。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        nodes: dict[str, DependencyNode]
        edges: list[tuple[str, str]]
        root_package: str | None

    def export_graphviz(self, output: Path | None = None) -> str:
        """导出 Graphviz DOT 格式.

        V2.20 P4-12 拆分: 抽 _render_graphviz_nodes + _render_graphviz_edges,
        主函数 1 行委托 + 可选写入.
        """
        lines = ["digraph dependencies {"]
        lines.append("  rankdir=LR;")
        lines.append("  node [shape=box, style=filled];")
        lines.extend(self._render_graphviz_nodes())
        lines.extend(self._render_graphviz_edges())
        lines.append("}")

        dot_content = "\n".join(lines)

        if output:
            output.write_text(dot_content)

        return dot_content

    def _render_graphviz_nodes(self) -> list[str]:
        """渲染 Graphviz 节点行 (含颜色 + label).

        Returns:
            DOT 节点行列表
        """
        lines: list[str] = []
        for node_id, node in self.nodes.items():
            color = "lightgreen" if node.is_direct else "lightblue"
            if node.vulnerabilities:
                color = "lightcoral"
            label = f"{node.name}\\n{node.version}\\n({node.ecosystem})"
            lines.append(f'  "{node_id}" [label="{label}", fillcolor="{color}"];')
        return lines

    def _render_graphviz_edges(self) -> list[str]:
        """渲染 Graphviz 边行.

        Returns:
            DOT 边行列表
        """
        return [f'  "{from_id}" -> "{to_id}";' for from_id, to_id in self.edges]

    def export_mermaid(self, output: Path | None = None) -> str:
        """导出 Mermaid 图表格式"""
        lines = ["graph TD"]

        for node_id, node in self.nodes.items():
            # 简化节点 ID 用于 Mermaid
            short_id = node_id.replace(":", "_").replace(".", "_").replace("-", "_")
            label = f"{node.name}@{node.version}"
            if node.vulnerabilities:
                label += " ⚠️"
            lines.append(f'  {short_id}["{label}"]')

        for from_id, to_id in self.edges:
            short_from = from_id.replace(":", "_").replace(".", "_").replace("-", "_")
            short_to = to_id.replace(":", "_").replace(".", "_").replace("-", "_")
            lines.append(f"  {short_from} --> {short_to}")

        mermaid_content = "\n".join(lines)

        if output:
            output.write_text(mermaid_content)

        return mermaid_content

    def to_json(self) -> str:
        """导出为 JSON"""
        data = {
            "nodes": {
                k: {
                    "name": v.name,
                    "version": v.version,
                    "ecosystem": v.ecosystem,
                    "license": v.license,
                    "is_direct": v.is_direct,
                    "vulnerabilities": v.vulnerabilities,
                    "incoming": list(v.incoming),
                    "outgoing": list(v.outgoing),
                }
                for k, v in self.nodes.items()
            },
            "edges": self.edges,
            "root": self.root_package,
        }
        return json.dumps(data, indent=2)
