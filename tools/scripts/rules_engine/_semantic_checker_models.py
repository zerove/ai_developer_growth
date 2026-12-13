"""SemanticChecker 数据模型域（拆分自 semantic_checker 门面，方法体逐字搬移）。

承载 ImportGraph（add_edge / find_cycles / find_unused_imports）、
ComplexityMetrics、SemanticResult 三类，逐字搬移自原 semantic_checker.py；
类名与字段/方法集合保全，__module__ 由门面回填为门面。四类中仅
ImportGraph 含方法，其 find_unused_imports 内部调用既有的
_semantic_import_checks 辅助（本次零触碰），保持原样。
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from tools.scripts.rules_engine._semantic_import_checks import (
    SemanticIssue,
    _check_from_import,
    _check_module_import,
)
from tools.scripts.rules_engine.ast_parser import ImportInfo


@dataclass
class ImportGraph:
    """Dependency graph for a project."""

    nodes: set[str] = field(default_factory=set)
    edges: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    reverse_edges: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))

    def add_edge(self, source: str, target: str) -> None:
        """Add a dependency edge."""
        self.nodes.add(source)
        self.nodes.add(target)
        self.edges[source].add(target)
        self.reverse_edges[target].add(source)

    def find_cycles(self) -> list[list[str]]:
        """Find import cycles using DFS."""
        cycles: list[list[str]] = []
        visited: set[str] = set()
        rec_stack: set[str] = set()
        path: list[str] = []

        def dfs(node: str) -> None:
            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            for neighbor in self.edges.get(node, set()):
                if neighbor not in visited:
                    dfs(neighbor)
                elif neighbor in rec_stack:
                    # Found cycle
                    cycle_start = path.index(neighbor)
                    cycle = path[cycle_start:] + [neighbor]
                    cycles.append(cycle)

            path.pop()
            rec_stack.discard(node)

        for node in self.nodes:
            if node not in visited:
                dfs(node)

        return cycles

    def find_unused_imports(
        self, file_imports: dict[str, list[ImportInfo]], file_content: dict[str, str]
    ) -> list[SemanticIssue]:
        """Find imports that are not used in the file (V2.21 P5-41 拆分: 抽 _check_from_import + _check_module_import)."""
        issues: list[SemanticIssue] = []

        for filepath, imports in file_imports.items():
            content = file_content.get(filepath, "")
            for imp in imports:
                if imp.is_from and imp.names:
                    _check_from_import(filepath, imp, content, issues)
                elif not imp.is_from and imp.module:
                    _check_module_import(filepath, imp, content, issues)

        return issues


@dataclass
class ComplexityMetrics:
    """Code complexity metrics for a file or project."""

    total_functions: int = 0
    total_classes: int = 0
    total_imports: int = 0
    total_lines: int = 0
    avg_function_length: float = 0.0
    max_function_length: int = 0
    avg_complexity: float = 0.0
    max_complexity: int = 0
    functions_without_docstring: int = 0
    classes_without_docstring: int = 0
    long_functions: list[str] = field(default_factory=list)
    complex_functions: list[str] = field(default_factory=list)


@dataclass
class SemanticResult:
    """Results from semantic analysis."""

    issues: list[SemanticIssue]
    metrics: ComplexityMetrics
    import_graph: ImportGraph
    parse_errors: list[SemanticIssue]
    analysis_time_ms: float
    files_analyzed: int


__all__ = ["ComplexityMetrics", "ImportGraph", "SemanticResult"]
