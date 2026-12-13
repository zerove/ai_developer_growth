"""SemanticChecker 指标域混入（拆分自 semantic_checker 门面，方法体逐字搬移）。

承载 _calculate_metrics / _accumulate_function_metrics /
_accumulate_class_metrics / _compute_averages 四方法，逐字搬移自原
semantic_checker.py（类内缩进不变）；_calculate_metrics 对同域三辅助的
调用保持 self 直调，同属指标域无需经门面解析。
"""

from __future__ import annotations

from typing import Any

from tools.scripts.rules_engine.ast_parser import FileAST

from ._semantic_checker_models import ComplexityMetrics


class _MetricsMixin:
    """语义指标计算域混入：四方法（逐字搬移）。"""

    def _calculate_metrics(self, file_asts: dict[str, FileAST]) -> ComplexityMetrics:
        """Calculate aggregate complexity metrics (V2.21 P5-39 拆分: 抽 _accumulate_*_metrics + _compute_averages)."""
        metrics = ComplexityMetrics()

        total_func_length = 0
        total_complexity = 0

        for ast_result in file_asts.values():
            metrics.total_functions += len(ast_result.functions)
            metrics.total_classes += len(ast_result.classes)
            metrics.total_imports += len(ast_result.imports)
            metrics.total_lines += ast_result.total_lines  # Phase 33b-10 fix (ADR-051)

            total_func_length, total_complexity = self._accumulate_function_metrics(
                ast_result.functions, metrics, total_func_length, total_complexity
            )
            self._accumulate_class_metrics(ast_result.classes, metrics)

        if metrics.total_functions > 0:
            self._compute_averages(metrics, total_func_length, total_complexity)

        return metrics

    def _accumulate_function_metrics(
        self,
        functions: list[Any],
        metrics: ComplexityMetrics,
        total_func_length: int,
        total_complexity: int,
    ) -> tuple[int, int]:
        """累加单文件所有函数的指标 (方法级 helper).

        Args:
            functions: function 列表
            metrics: 累积目标 metrics
            total_func_length: 累计函数行数
            total_complexity: 累计圈复杂度

        Returns:
            (new_total_func_length, new_total_complexity) 元组
        """
        for func in functions:
            total_func_length += func.body_lines
            total_complexity += func.complexity
            if func.body_lines > metrics.max_function_length:
                metrics.max_function_length = func.body_lines
            if func.complexity > metrics.max_complexity:
                metrics.max_complexity = func.complexity
            if func.body_lines > 50:
                metrics.long_functions.append(f"{func.class_name}.{func.name}" if func.class_name else func.name)
            if func.complexity > 10:
                metrics.complex_functions.append(f"{func.class_name}.{func.name}" if func.class_name else func.name)
            if func.docstring is None and not func.name.startswith("_"):
                metrics.functions_without_docstring += 1
        return total_func_length, total_complexity

    def _accumulate_class_metrics(self, classes: list[Any], metrics: ComplexityMetrics) -> None:
        """累加单文件所有 class 的指标 (方法级 helper, 内部修改 metrics).

        Args:
            classes: class 列表
            metrics: 累积目标 metrics
        """
        for cls in classes:
            if cls.docstring is None and not cls.name.startswith("_"):
                metrics.classes_without_docstring += 1

    def _compute_averages(self, metrics: ComplexityMetrics, total_func_length: int, total_complexity: int) -> None:
        """计算 avg 函数长度 + 圈复杂度 (方法级 helper, 内部修改 metrics).

        Args:
            metrics: 累积目标 metrics
            total_func_length: 累计函数行数
            total_complexity: 累计圈复杂度
        """
        metrics.avg_function_length = total_func_length / metrics.total_functions
        metrics.avg_complexity = total_complexity / metrics.total_functions


__all__ = ["_MetricsMixin"]
