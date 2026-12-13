"""AST-based safe code transformation engine.

Provides structured code transformations that preserve formatting
and are safe to apply automatically.

Usage:
    from tools.scripts.rules_engine.ast_fixer import ASTFixer

    fixer = ASTFixer()
    result = fixer.fix_file(filepath, rules)

门面（ADR-103 模式拆分）：原 503 行单体按 AST 逐字切分为
_ast_fixer_models（FixResult / FixReport 数据模型）、
_ast_fixer_strategies（_FixStrategiesMixin：__init__ + 五个 _fix_*
策略方法）、_ast_fixer_core（_FixCoreMixin：fix_file / fix_content /
_verify_syntax / _apply_fix / format_fix_report）、
_ast_fixer_resolver（跨域互调门面解析器真源）。ASTFixer 由两混入
在门面组合，类名与方法集合保全、__module__ 为本门面；跨策略域互调
经解析器按名从本门面类解析，使测试 patch 面（ASTFixer.
_fix_empty_functions）经门面到达真实调用路径。本门面保留全部原顶层
符号与导入名（含原文件导入名 python_ast / re / time / Any /
ASTParser / FileAST / get_parser 及三类），使
from tools.scripts.rules_engine.ast_fixer import ... 与相对导入
.ast_fixer 均可用。子模块不运行时 import 本门面（TYPE_CHECKING
存根仅类型层），无循环导入；无运行时空桩、无 Any 兜底调用。
"""

from __future__ import annotations

import ast as python_ast
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.scripts.rules_engine.ast_parser import ASTParser, FileAST, get_parser

from ._ast_fixer_core import _FixCoreMixin as _FixCoreMixin
from ._ast_fixer_models import FixReport as FixReport
from ._ast_fixer_models import FixResult as FixResult
from ._ast_fixer_strategies import _FixStrategiesMixin as _FixStrategiesMixin


class ASTFixer(_FixStrategiesMixin, _FixCoreMixin):
    """AST-based code fixer with safety guarantees（门面组合，策略域 + 核心域）。"""


ASTFixer.__module__ = __name__
FixResult.__module__ = __name__
FixReport.__module__ = __name__

__all__ = [
    "ASTFixer",
    "ASTParser",
    "Any",
    "FileAST",
    "FixReport",
    "FixResult",
    "Path",
    "dataclass",
    "get_parser",
    "python_ast",
    "re",
    "time",
]
