"""misc_runner dep-graph 命令域真源（ADR-103 模式）。

从 ``misc_runner.py`` 按 AST 段落逐字搬移 dep-graph 簇 9 函数（含公共助手
``_emit_or_write``）；函数体零改动，仅两类 patch 面调用点经门面解析器
（ADR-103 模式）到达：``_dep_graph_build`` 内 ``SupplyChainScanner`` 与
``analyze_dependency_graph`` 构造/调用点（测试以 patch.object(mr, ...) 替换），
及 ``_handle_dep_graph`` 的 handlers 分发表。``_load_sbom_file`` 同簇直调
沿用子模块绑定（无 patch 面）。注释中文语义保全。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.scripts.dependency_graph import (
    CircularDependency,
    DependencyConflict,
    DependencyGraph,
)
from tools.scripts.hooks._misc_runner_resolver import _resolve_attr
from tools.scripts.supply_chain import SBOM


def _emit_or_write(output: str, output_path: Path | None, label: str) -> None:
    """输出到文件或 stdout 的公共助手。"""
    if output_path:
        output_path.write_text(output)
        print(f"{label} written to {output_path}")
    else:
        print(output)


def _dep_graph_build(project_root: Path, sbom_path: Path | None = None) -> DependencyGraph:
    """生成 SBOM 并构建依赖图。

    Args:
        project_root: 项目根目录
        sbom_path: SBOM 文件路径; 给定则直接消费该文件, 否则扫描项目生成

    Returns:
        构建好的依赖图
    """
    if sbom_path is not None:
        sbom = _load_sbom_file(sbom_path)
        if sbom is None:
            raise ValueError(f"无法读取 SBOM 文件: {sbom_path}")
        return _resolve_attr("analyze_dependency_graph")(project_root, sbom)
    scanner = _resolve_attr("SupplyChainScanner")()
    sbom = scanner.generate_sbom(project_root)
    return _resolve_attr("analyze_dependency_graph")(project_root, sbom)


def _load_sbom_file(sbom_path: Path) -> SBOM | None:
    """读取 SBOM JSON 文件。

    Args:
        sbom_path: SBOM 文件路径

    Returns:
        解析出的 SBOM; 文件缺失或格式错误时返回 None
    """
    import json

    try:
        data = json.loads(sbom_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"无法读取 SBOM 文件 {sbom_path}: {exc}")
        return None
    return SBOM.from_dict(data)


def _dep_graph_analyze(graph: DependencyGraph, args: argparse.Namespace) -> int:
    """处理 dep-graph analyze 子命令。"""

    if args.format == "json":
        output = graph.to_json()
    elif args.format == "graphviz":
        output = graph.export_graphviz(args.output)
    elif args.format == "mermaid":
        output = graph.export_mermaid(args.output)
    else:  # tree
        dep_tree = graph.get_dependency_tree(max_depth=args.max_depth)
        output = json.dumps(dep_tree, indent=2, ensure_ascii=False)

    _emit_or_write(output, args.output, "Dependency graph")
    return 0


def _dep_graph_circular(graph: DependencyGraph, args: argparse.Namespace) -> int:
    """处理 dep-graph circular 子命令。"""

    cycles: list[CircularDependency] = graph.detect_circular_dependencies()
    output = json.dumps(
        [{"cycle": c.cycle, "ecosystems": c.ecosystems, "severity": c.severity} for c in cycles],
        indent=2,
        ensure_ascii=False,
    )
    _emit_or_write(output, args.output, "Circular dependencies")

    if cycles:
        print(f"\n⚠️  Found {len(cycles)} circular dependency(ies)")
        for c in cycles:
            print(f"  {' -> '.join(c.cycle)}")
        return 1
    print("✅ No circular dependencies found")
    return 0


def _dep_graph_conflicts(graph: DependencyGraph, args: argparse.Namespace) -> int:
    """处理 dep-graph conflicts 子命令。"""

    conflicts: list[DependencyConflict] = graph.detect_conflicts()
    output = json.dumps(
        [{"package": conf.package_name, "versions": conf.versions, "severity": conf.severity} for conf in conflicts],
        indent=2,
        ensure_ascii=False,
    )
    _emit_or_write(output, args.output, "Conflicts")

    if conflicts:
        print(f"\n⚠️  Found {len(conflicts)} version conflict(s)")
        for conf in conflicts:
            print(f"  {conf.package_name}: {list(conf.versions.keys())}")
        return 1
    print("✅ No version conflicts found")
    return 0


def _dep_graph_impact(graph: DependencyGraph, args: argparse.Namespace) -> int:
    """处理 dep-graph impact 子命令。"""

    impacts = graph.analyze_impact(args.package, args.version)
    output = json.dumps(
        [
            {
                "package": i.package,
                "version": i.version,
                "direct_dependents": i.direct_dependents,
                "transitive_dependents": i.transitive_dependents,
                "total_affected": i.total_affected,
                "critical_path": i.critical_path,
            }
            for i in impacts
        ],
        indent=2,
        ensure_ascii=False,
    )
    _emit_or_write(output, args.output, "Impact analysis")

    if not impacts:
        print(f"Package {args.package} not found in dependencies")
        return 1

    for i in impacts:
        print(f"\nPackage: {i.package}@{i.version}")
        print(f"  Direct dependents: {len(i.direct_dependents)}")
        print(f"  Transitive dependents: {len(i.transitive_dependents)}")
        print(f"  Total affected: {i.total_affected}")
        if i.critical_path:
            print(f"  Critical path: {' -> '.join(i.critical_path)}")

    return 0


def _dep_graph_export(graph: DependencyGraph, args: argparse.Namespace) -> int:
    """处理 dep-graph export 子命令 (mermaid / graphviz)。"""

    output = graph.export_graphviz(args.output) if args.format == "graphviz" else graph.export_mermaid(args.output)
    _emit_or_write(output, args.output, "Dependency graph")
    return 0


def _handle_dep_graph(args: argparse.Namespace) -> int:
    """Handle dep-graph command."""
    project_root = args.path
    if not project_root.exists():
        print(f"Path not found: {project_root}")
        return 1

    try:
        graph = _dep_graph_build(project_root, getattr(args, "sbom", None))
    except ValueError as exc:
        print(str(exc))
        return 1
    action = args.dep_graph_action

    handlers = {
        "analyze": _resolve_attr("_dep_graph_analyze"),
        "circular": _resolve_attr("_dep_graph_circular"),
        "conflicts": _resolve_attr("_dep_graph_conflicts"),
        "impact": _resolve_attr("_dep_graph_impact"),
        "export": _resolve_attr("_dep_graph_export"),
    }
    handler = handlers.get(action)
    if handler is None:
        print(f"Unknown dep-graph action: {action}")
        return 1
    return handler(graph, args)
