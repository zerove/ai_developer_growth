"""SemanticChecker 检查域混入（拆分自 semantic_checker 门面，方法体逐字搬移）。

承载 _check_complexity / _check_missing_docstrings 两方法，逐字搬移自原
semantic_checker.py（类内缩进不变）；方法体不调用 SemanticChecker 其他
域方法，无跨域互调。门面组合后与扫描域、指标域共同构成 SemanticChecker。
"""

from __future__ import annotations

from pathlib import Path

from tools.scripts.rules_engine._semantic_import_checks import SemanticIssue
from tools.scripts.rules_engine.ast_parser import FileAST


class _ChecksMixin:
    """语义检查规则域混入：两方法（逐字搬移）。"""

    def _check_complexity(self, file_asts: dict[str, FileAST], base_dir: Path) -> list[SemanticIssue]:
        """Check for overly complex functions."""
        issues: list[SemanticIssue] = []

        for filepath, ast_result in file_asts.items():
            for func in ast_result.functions:
                if func.body_lines > 50:
                    issues.append(
                        SemanticIssue(
                            rule_id="long-function",
                            severity="warning",
                            category="complexity",
                            file=filepath,
                            line=func.line,
                            message=f"Function '{func.name}' is {func.body_lines} lines long (>50)",
                            fix_hint="Break into smaller functions",
                        )
                    )

                if func.complexity > 10:
                    issues.append(
                        SemanticIssue(
                            rule_id="high-complexity",
                            severity="warning",
                            category="complexity",
                            file=filepath,
                            line=func.line,
                            message=f"Function '{func.name}' has complexity {func.complexity} (>10)",
                            fix_hint="Simplify control flow or extract helper functions",
                        )
                    )

                if func.is_method and func.name.startswith("_") and not func.name.startswith("__"):
                    pass  # private methods are OK

        return issues

    def _check_missing_docstrings(self, file_asts: dict[str, FileAST], base_dir: Path) -> list[SemanticIssue]:
        """Check for missing docstrings on public functions/classes."""
        issues: list[SemanticIssue] = []

        for filepath, ast_result in file_asts.items():
            for func in ast_result.functions:
                if not func.name.startswith("_") and func.docstring is None:
                    issues.append(
                        SemanticIssue(
                            rule_id="missing-docstring",
                            severity="info",
                            category="documentation",
                            file=filepath,
                            line=func.line,
                            message=f"Public function '{func.name}' has no docstring",
                            fix_hint=f'Add docstring: """{func.name} ... """',
                        )
                    )

            for cls in ast_result.classes:
                if not cls.name.startswith("_") and cls.docstring is None:
                    issues.append(
                        SemanticIssue(
                            rule_id="missing-docstring",
                            severity="info",
                            category="documentation",
                            file=filepath,
                            line=cls.line,
                            message=f"Public class '{cls.name}' has no docstring",
                            fix_hint=f'Add docstring: """{cls.name} ... """',
                        )
                    )

        return issues


__all__ = ["_ChecksMixin"]
