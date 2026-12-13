"""SemanticChecker 扫描域混入（拆分自 semantic_checker 门面，方法体逐字搬移）。

承载 __init__ / analyze_file / analyze_directory / _parse_single_file /
_emit_import_cycle_issues / _collect_source_files 六方法，逐字搬移自原
semantic_checker.py（类内缩进不变；仅跨域调用点 _check_complexity /
_check_missing_docstrings / _calculate_metrics 改经门面解析，见下）；
同域调用（_collect_source_files、_parse_single_file、
_emit_import_cycle_issues）保持 self 直调，跨域调用一律经
_semantic_checker_resolver._resolve_method 按名从门面 SemanticChecker
解析为绑定方法，使测试对门面类方法的 patch 到达真实调用路径。
self.import_graph 的实例级方法调用（find_unused_imports / find_cycles）
保持实例查找原样，实例级 monkeypatch 天然生效。

TYPE_CHECKING 存根仅在类型层声明 SemanticChecker 组合类供存根引用，
运行时不导入门面（避免循环导入），且不参与任何运行期调用。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts.rules_engine._semantic_import_checks import SemanticIssue
from tools.scripts.rules_engine.ast_parser import ASTParser, FileAST, ImportInfo, get_parser

from ._semantic_checker_models import ImportGraph, SemanticResult
from ._semantic_checker_resolver import _resolve_method

if TYPE_CHECKING:
    from .semantic_checker import SemanticChecker as SemanticChecker


class _ScanMixin:
    """语义分析扫描域混入：六方法（逐字搬移，跨域调用经门面解析）。"""

    parser: ASTParser  # 类型层声明：实例由本域 __init__ 注入 get_parser() 结果
    import_graph: ImportGraph  # 类型层声明：实例由本域 __init__ 注入 ImportGraph()

    def __init__(self) -> None:
        self.parser: ASTParser = get_parser()
        self.import_graph = ImportGraph()

    def analyze_file(self, filepath: Path, language: str | None = None) -> FileAST | None:
        """Analyze a single file using AST parsing."""
        return self.parser.parse_file(filepath, language)

    def analyze_directory(
        self,
        dirpath: Path,
        languages: list[str] | None = None,
        max_files: int = 1000,
    ) -> SemanticResult:
        """Analyze an entire directory for semantic issues.

        Args:
            dirpath: Directory to analyze.
            languages: Filter to these languages only.
            max_files: Maximum files to analyze.

        Returns:
            SemanticResult with all findings.
        """
        start_time = time.monotonic()
        issues: list[SemanticIssue] = []
        parse_errors: list[SemanticIssue] = []
        file_asts: dict[str, FileAST] = {}
        file_imports: dict[str, list[ImportInfo]] = {}
        file_content: dict[str, str] = {}

        # Collect source files
        source_files = self._collect_source_files(dirpath, languages, max_files)

        # Parse all files
        for filepath in source_files:
            new_issues, ast_result, rel_path, content = self._parse_single_file(filepath, dirpath)
            parse_errors.extend(new_issues)
            if ast_result is not None:
                file_asts[rel_path] = ast_result
                file_imports[rel_path] = ast_result.imports
                if content is not None:
                    file_content[rel_path] = content

        # Run semantic checks
        issues.extend(_resolve_method(self, "_check_complexity")(file_asts, dirpath))
        issues.extend(_resolve_method(self, "_check_missing_docstrings")(file_asts, dirpath))
        issues.extend(self.import_graph.find_unused_imports(file_imports, file_content))
        # Import cycles
        self._emit_import_cycle_issues(issues)

        # Calculate metrics
        metrics = _resolve_method(self, "_calculate_metrics")(file_asts)

        analysis_time = (time.monotonic() - start_time) * 1000

        return SemanticResult(
            issues=issues,
            metrics=metrics,
            import_graph=self.import_graph,
            parse_errors=parse_errors,
            analysis_time_ms=analysis_time,
            files_analyzed=len(file_asts),
        )

    def _parse_single_file(
        self, filepath: Path, dirpath: Path
    ) -> tuple[list[SemanticIssue], FileAST | None, str, str | None]:
        """解析单文件 (方法级 helper, 返回 parse_errors + ast + rel_path + content).

        Args:
            filepath: 文件路径
            dirpath: 扫描根目录

        Returns:
            (parse_errors, ast_result, rel_path, content) 四元组
        """
        parse_errors: list[SemanticIssue] = []
        try:
            ast_result = self.parser.parse_file(filepath, use_cache=True)
        except Exception as e:  # noqa: BLE001 -- 文件解析为外部边界，失败转 parse-failure issue
            parse_errors.append(
                SemanticIssue(
                    rule_id="parse-failure",
                    severity="error",
                    category="syntax",
                    file=str(filepath.relative_to(dirpath)),
                    line=0,
                    message=f"Failed to parse file: {e}",
                    fix_hint="Check file encoding and syntax",
                )
            )
            return parse_errors, None, "", None

        if ast_result is None:
            return parse_errors, None, "", None

        rel_path = str(filepath.relative_to(dirpath))
        for imp in ast_result.imports:
            if imp.module:
                self.import_graph.add_edge(rel_path, imp.module)

        for error_node in ast_result.error_nodes:
            parse_errors.append(
                SemanticIssue(
                    rule_id="parse-error",
                    severity="error",
                    category="syntax",
                    file=rel_path,
                    line=error_node.line,
                    message=f"Syntax error at line {error_node.line}: {error_node.name[:80]}",
                    fix_hint="Fix syntax error",
                )
            )

        try:
            content = filepath.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            content = None
        return parse_errors, ast_result, rel_path, content

    def _emit_import_cycle_issues(self, issues: list[SemanticIssue]) -> None:
        """检测 import 循环并 append 到 issues (方法级 helper, 内部修改 issues).

        Args:
            issues: 累积目标列表
        """
        cycles = self.import_graph.find_cycles()
        for cycle in cycles:
            issues.append(
                SemanticIssue(
                    rule_id="import-cycle",
                    severity="warning",
                    category="architecture",
                    file=cycle[0] if cycle else "",
                    line=0,
                    message=f"Import cycle detected: {' -> '.join(cycle)}",
                    fix_hint="Refactor to break the import cycle",
                    context={"cycle": cycle},
                )
            )

    def _collect_source_files(self, dirpath: Path, languages: list[str] | None, max_files: int) -> list[Path]:
        """Collect source files from directory."""
        extensions = {
            "python": {".py"},
            "javascript": {".js", ".jsx", ".mjs"},
            "typescript": {".ts", ".tsx"},
            "rust": {".rs"},
            "go": {".go"},
            "java": {".java"},
            "ruby": {".rb"},
        }

        if languages:
            exts: set[str] = set()
            for lang in languages:
                exts.update(extensions.get(lang, set()))
        else:
            exts = set()
            for ext_set in extensions.values():
                exts.update(ext_set)

        ignore_dirs = {
            "node_modules",
            ".git",
            "__pycache__",
            ".venv",
            "venv",
            "dist",
            "build",
            ".cache",
            "site",
        }

        files: list[Path] = []
        for ext in exts:
            for filepath in dirpath.rglob(f"*{ext}"):
                if any(d in filepath.parts for d in ignore_dirs):
                    continue
                files.append(filepath)
                if len(files) >= max_files:
                    return files

        return sorted(files)


__all__ = ["_ScanMixin"]
