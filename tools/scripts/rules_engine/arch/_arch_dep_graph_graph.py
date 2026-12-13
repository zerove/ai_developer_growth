"""arch DependencyGraph 图构建与检测真源（ADR-136），由门面 dependency_graph 再导出。"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from ._arch_dep_graph_models import (
    ANALYZED_LANGUAGES,
    IMPORT_PATTERNS,
    LANGUAGE_EXTS,
    ArchitectureSettings,
    DependencyIssue,
)
from ._dependency_graph_helpers import _is_exempted_cycle as _is_exempted_cycle
from ._dependency_graph_helpers import _js_candidates, _matches_exclude, _python_candidates, _python_import_specifiers


class DependencyGraph:
    """Analyze module dependencies and detect architecture issues."""

    def __init__(self) -> None:
        self._graph: dict[str, set[str]] = defaultdict(set)
        self._file_to_module: dict[str, str] = {}
        self._module_to_files: dict[str, list[str]] = defaultdict(list)
        # 模块路径(去扩展名) -> 文件相对路径; 用于把 import 说明符解析到真实模块
        self._module_index: dict[str, str] = {}

    def analyze_directory(self, dirpath: Path, languages: list[str] | None = None) -> list[DependencyIssue]:
        """Analyze all source files in directory and find architecture issues.

        Args:
            dirpath: Project root directory.
            languages: Languages to analyze (None = all supported).

        Returns:
            List of architecture issues found.
        """
        issues: list[DependencyIssue] = []
        settings = ArchitectureSettings.from_yaml(dirpath / ".adg" / "architecture.yml")

        # 1. Build dependency graph
        self._build_graph(dirpath, languages or list(ANALYZED_LANGUAGES))

        # 2. Detect cycles
        issues.extend(self._find_cycles(settings))

        # 3. Detect hub modules (threshold from config, default 25; skip __init__.py)
        if settings.hub_detection_enabled:
            issues.extend(self._find_hubs(settings.hub_threshold, settings.hub_exclude_patterns))

        return issues

    def _build_graph(self, dirpath: Path, languages: list[str]) -> None:
        """Scan files and build import dependency graph (V2.21 P5-56 拆分: 抽 _collect_code_files + _extract_imports_in_file, 方法级 helper)."""
        code_files = self._collect_code_files(dirpath, languages)
        self._build_module_index(code_files, dirpath)

        for filepath in code_files:
            try:
                content = filepath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            self._extract_imports_in_file(filepath, dirpath, content)

    def _build_module_index(self, code_files: list[Path], dirpath: Path) -> None:
        """建立"模块路径(去扩展名) → 文件相对路径"索引, 供 import 解析。

        同时登记包目录 (``pkg/__init__.py`` → ``pkg``) 与 Python 点号形式
        (``pkg.mod`` → ``pkg/mod.py``), 使绝对导入也能解析。
        """
        for filepath in code_files:
            rel = str(filepath.relative_to(dirpath))
            stem = rel.rsplit(".", 1)[0]
            self._module_index.setdefault(stem, rel)
            if stem.endswith("/__init__"):
                self._module_index.setdefault(stem[: -len("/__init__")], rel)
            if filepath.suffix.lower() == ".py":
                self._module_index.setdefault(stem.replace("/", "."), rel)

    def _collect_code_files(self, dirpath: Path, languages: list[str]) -> list[Path]:
        """收集指定语言的代码文件, 跳过 ignore 目录 (方法级 helper).

        Args:
            dirpath: 扫描根目录
            languages: 目标语言列表

        Returns:
            文件路径列表
        """
        exts: list[str] = []
        for lang in languages:
            exts.extend(LANGUAGE_EXTS.get(lang, []))
        code_files: list[Path] = []
        for ext in exts:
            code_files.extend(dirpath.rglob(f"*{ext}"))
        ignore_dirs = {
            "__pycache__",
            ".git",
            "node_modules",
            ".venv",
            "dist",
            "build",
            ".mypy_cache",
        }
        return [f for f in code_files if not any(d in f.parts for d in ignore_dirs)]

    def _extract_imports_in_file(self, filepath: Path, dirpath: Path, content: str) -> None:
        """从单文件提取 import, 内部更新 self._graph/_file_to_module/_module_to_files.

        只保留**能解析到树内模块**的依赖: 标准库/第三方不入图, 图因此只表达
        项目内部依赖 (hub 统计与循环检测才有意义)。

        Args:
            filepath: 文件路径
            dirpath: 扫描根目录
            content: 文件内容
        """
        lang = self._detect_lang(filepath)
        rel = str(filepath.relative_to(dirpath))
        self._file_to_module[rel] = rel
        self._module_to_files[rel].append(rel)

        for specifier in self._iter_imports(lang, content):
            target = self._resolve_import(specifier, lang, rel)
            if target is None:
                continue  # 外部依赖 (标准库/第三方) 不入图
            if target == rel:
                continue  # 自引用 (模块导入自己)
            self._graph[rel].add(target)

    def _iter_imports(self, lang: str, content: str) -> list[str]:
        """列出文件中的 import 说明符 (Python 走 ast, 其余走正则)。"""
        if lang == "python":
            return _python_import_specifiers(content)
        patterns = IMPORT_PATTERNS.get(lang, [])
        if not patterns:
            return []
        specifiers: list[str] = []
        for pattern in patterns:
            for match in re.finditer(pattern, content):
                specifiers.append(match.group(1))
        return specifiers

    def _resolve_import(self, specifier: str, lang: str, importer_rel: str) -> str | None:
        """把 import 说明符解析为树内**文件相对路径**; 解析不到返回 None。"""
        for candidate in self._import_candidates(specifier, lang, importer_rel):
            target = self._module_index.get(candidate)
            if target is not None:
                return target
        return None

    def _import_candidates(self, specifier: str, lang: str, importer_rel: str) -> list[str]:
        """给出 import 说明符可能对应的模块键 (按优先级)。"""
        if lang == "python":
            return _python_candidates(specifier, importer_rel)
        if lang in ("javascript", "typescript"):
            return _js_candidates(specifier, importer_rel)
        if lang == "java":
            return [specifier.replace(".", "/")]
        if lang == "rust":
            return [specifier.replace("::", "/")]
        return []  # Go 的 import 是模块路径, 无法映射到文件

    def _find_cycles(self, settings: ArchitectureSettings | None = None) -> list[DependencyIssue]:
        """Detect circular dependencies using DFS.

        Args:
            settings: 架构设置 (启用开关、最大环长、已登记豁免)；None 用默认值。
        """
        settings = settings or ArchitectureSettings()
        if not settings.cycle_detection_enabled:
            return []
        issues: list[DependencyIssue] = []
        visited: set[str] = set()
        path: list[str] = []

        def dfs(node: str) -> None:
            if node in path:
                cycle_start = path.index(node)
                cycle = path[cycle_start:] + [node]
                if len(cycle) - 1 > settings.max_cycle_length:
                    return
                if _is_exempted_cycle(cycle, settings.cycle_exemptions):
                    return
                issues.append(
                    DependencyIssue(
                        severity="error",
                        category="cycle",
                        file=node,
                        line=1,
                        message=f"Circular dependency detected: {' → '.join(cycle)}",
                        related_files=cycle,
                    )
                )
                return
            if node in visited:
                return
            visited.add(node)
            path.append(node)
            for neighbor in sorted(self._graph.get(node, set())):
                if neighbor in self._file_to_module or neighbor in self._graph:
                    dfs(neighbor)
            path.pop()

        for node in list(self._graph.keys()):
            dfs(node)

        return issues

    def _find_hubs(self, max_deps: int = 25, exclude_patterns: list[str] | None = None) -> list[DependencyIssue]:
        """Detect hub modules that depend on too many other modules.

        Args:
            max_deps: Maximum allowed dependencies before warning.
                      Raised from 15 to 25 because orchestrator/entry-point
                      files naturally import many modules.
            exclude_patterns: 排除的模块路径片段 (glob), 如 ``**/__init__.py``。
        """
        issues: list[DependencyIssue] = []
        excludes = list(exclude_patterns or [])
        for module, deps in self._graph.items():
            # Skip __init__.py files (they are package aggregators by design)
            if "__init__.py" in module or module.endswith("__init__"):
                continue
            if _matches_exclude(module, excludes):
                continue
            if len(deps) > max_deps:
                issues.append(
                    DependencyIssue(
                        severity="warning",
                        category="hub",
                        file=module,
                        line=1,
                        message=f"Module depends on {len(deps)} modules (max {max_deps}) — consider splitting",
                        related_files=list(deps),
                    )
                )
        return issues

    def _detect_lang(self, filepath: Path) -> str:
        ext = filepath.suffix.lower()
        for lang, exts in LANGUAGE_EXTS.items():
            if ext in exts:
                return lang
        return "unknown"

    @property
    def module_count(self) -> int:
        return len(self._graph)

    @property
    def edge_count(self) -> int:
        return sum(len(deps) for deps in self._graph.values())
