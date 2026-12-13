"""Semantic code analysis engine using AST parsing.

Performs cross-file dependency analysis, unused import detection,
import cycle detection, and code complexity metrics.

Usage:
    from tools.scripts.rules_engine.semantic_checker import SemanticChecker

    checker = SemanticChecker()
    results = checker.analyze_directory(project_path)

门面（ADR-103 模式拆分）：原 463 行单体按 AST 逐字切分为
_semantic_checker_models（ImportGraph / ComplexityMetrics /
SemanticResult 数据模型）、_semantic_checker_scan（_ScanMixin：
__init__ / analyze_file / analyze_directory / _parse_single_file /
_emit_import_cycle_issues / _collect_source_files 六方法）、
_semantic_checker_checks（_ChecksMixin：_check_complexity /
_check_missing_docstrings 两方法）、_semantic_checker_metrics
（_MetricsMixin：_calculate_metrics 等四方法）、
_semantic_checker_resolver（跨域互调门面解析器真源）。SemanticChecker
由三混入在门面组合，类名与方法集合保全、__module__ 为本门面；扫描域
对检查域与指标域的跨域调用经解析器按名从本门面类解析，使测试 patch
面（实例级 import_graph.find_cycles、parser.parse_file 等）经门面到达
真实调用路径。本门面保留全部原顶层符号与导入名（含原文件导入名
time / defaultdict / dataclass / field / Path / Any / SemanticIssue /
_check_from_import / _check_module_import / ASTParser / FileAST /
ImportInfo / get_parser 及四类），使
from tools.scripts.rules_engine.semantic_checker import ... 与相对导入
.semantic_checker 均可用。子模块不运行时 import 本门面（TYPE_CHECKING
存根仅类型层），无循环导入；无运行时桩、无 Any 兜底调用。既有
_semantic_import_checks.py 本次零触碰。
"""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tools.scripts.rules_engine._semantic_import_checks import (
    SemanticIssue as SemanticIssue,
)
from tools.scripts.rules_engine._semantic_import_checks import (
    _check_from_import as _check_from_import,
)
from tools.scripts.rules_engine._semantic_import_checks import (
    _check_module_import as _check_module_import,
)
from tools.scripts.rules_engine.ast_parser import ASTParser as ASTParser
from tools.scripts.rules_engine.ast_parser import FileAST as FileAST
from tools.scripts.rules_engine.ast_parser import ImportInfo as ImportInfo
from tools.scripts.rules_engine.ast_parser import get_parser as get_parser

from ._semantic_checker_checks import _ChecksMixin as _ChecksMixin
from ._semantic_checker_metrics import _MetricsMixin as _MetricsMixin
from ._semantic_checker_models import ComplexityMetrics as ComplexityMetrics
from ._semantic_checker_models import ImportGraph as ImportGraph
from ._semantic_checker_models import SemanticResult as SemanticResult
from ._semantic_checker_scan import _ScanMixin as _ScanMixin


class SemanticChecker(_ScanMixin, _ChecksMixin, _MetricsMixin):
    """Semantic code analysis using AST parsing（门面组合，扫描域 + 检查域 + 指标域）。"""


SemanticChecker.__module__ = __name__
ImportGraph.__module__ = __name__
ComplexityMetrics.__module__ = __name__
SemanticResult.__module__ = __name__

__all__ = [
    "ASTParser",
    "Any",
    "ComplexityMetrics",
    "FileAST",
    "ImportGraph",
    "ImportInfo",
    "Path",
    "SemanticChecker",
    "SemanticIssue",
    "SemanticResult",
    "_check_from_import",
    "_check_module_import",
    "dataclass",
    "defaultdict",
    "field",
    "get_parser",
    "time",
]
