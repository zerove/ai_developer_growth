"""ASTParser 私有 walk/parse 方法 mixin（ADR-014 渐进拆）。

从 ast_parser.py 拆出的按语言分组的私有方法，以 mixin 类形式提供。
依赖链: _ImportWalkers(基类, 含 import/globals/error/工具方法) ←
        _FunctionWalkers ← _ClassWalkers。
仅依赖 ast_nodes 数据层与 _ast_utils 工具函数，不依赖 ast_parser facade。

ADR-104（P2#2 巨型拆分续）: 本文件重写为门面，三类按类拆分迁入
_ast_walkers_imports.py（_ImportWalkers）、_ast_walkers_functions.py
（_FunctionWalkersFront，前半 7 方法）、_ast_walkers_classes.py（_ClassWalkers），类体逐字搬移、
行为不变。函数域因单类 353 行超 300 行阈值，组合类真源归门面，由两个混入
（Front 与 _FunctionWalkersPart2，前半 7 方法与后半 6 方法）多重继承组成完整
_FunctionWalkers；ast_parser 仅从门面取三类，不受影响。门面经显式 __all__ 再导出原顶层符号（含原文件导入名与三类），
保证 `from tools.scripts.rules_engine._ast_walkers import ...` 与子模块同一对象，
如 ast_parser.py 的多重继承组合（ASTParser(_ClassWalkers, _FunctionWalkers,
_ImportWalkers)）不受影响。
"""

from __future__ import annotations

from pathlib import Path as Path
from typing import Any as Any

from tools.scripts._common import detect_language as _common_detect_language

from ._ast_utils import _calculate_body_lines as _calculate_body_lines
from ._ast_utils import _count_nodes as _count_nodes
from ._ast_utils import _estimate_complexity_static as _estimate_complexity_static
from ._ast_utils import _extract_decorators as _extract_decorators
from ._ast_utils import _extract_docstring_static as _extract_docstring_static
from ._ast_utils import _extract_return_type as _extract_return_type
from ._ast_utils import _get_text_static as _get_text_static
from ._ast_utils import _parse_function_parameters as _parse_function_parameters
from ._ast_walkers_classes import _ClassWalkers as _ClassWalkersBase
from ._ast_walkers_functions import _FunctionWalkersFront as _FunctionWalkersFront
from ._ast_walkers_imports import _ImportWalkers as _ImportWalkers
from .ast_nodes import ASTNode as ASTNode
from .ast_nodes import ClassInfo as ClassInfo
from .ast_nodes import FunctionInfo as FunctionInfo
from .ast_nodes import ImportInfo as ImportInfo
from .ast_nodes import _TreeNode as _TreeNode


class _FunctionWalkersPart2(_ImportWalkers):
    """_FunctionWalkers 后半混入：Rust/Go 函数与通用 fallback（自 functions 文件按方法清单切出）。"""

    def _walk_rust_functions(
        self,
        node: _TreeNode,
        lines: list[str],
        result: list[FunctionInfo],
        class_name: str | None,
    ) -> None:
        """Walk Rust AST for function definitions (Phase 33b-7 fix, ADR-048: 迭代化)."""
        stack: list[tuple[_TreeNode, str | None]] = [(node, class_name)]
        while stack:
            current, cur_class = stack.pop()
            if current.type == "function_item":
                info = self._parse_rust_function(current, lines, cur_class)
                if info:
                    result.append(info)
                continue

            if current.type == "impl_item":
                type_name = self._get_child_name(current, lines)
                for child in current.children:
                    if child.type == "declaration_list":
                        for member in child.children:
                            stack.append((member, type_name))
                continue

            for child in current.children:
                stack.append((child, cur_class))

    def _parse_rust_function(self, node: _TreeNode, lines: list[str], class_name: str | None) -> FunctionInfo | None:
        """Parse a Rust function node."""
        name = self._get_child_name(node, lines) or "<unknown>"
        params: list[str] = []

        for child in node.children:
            if child.type == "parameters":
                for param in child.children:
                    if param.type == "parameter":
                        for sub in param.children:
                            if sub.type == "identifier":
                                params.append(self._get_text(sub, lines))

        return FunctionInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            params=params,
            decorators=[],
            return_type=None,
            docstring=None,
            body_lines=node.end_point[0] - node.start_point[0],
            complexity=1,
            is_method=class_name is not None,
            class_name=class_name,
        )

    def _walk_go_functions(
        self,
        node: _TreeNode,
        lines: list[str],
        result: list[FunctionInfo],
        class_name: str | None,
    ) -> None:
        """Walk Go AST for function definitions (Phase 33b-7 fix, ADR-048: 迭代化).

        V2.21 P5-44 拆分: 抽 _handle_function_declaration.
        type_declaration 由 _dispatch_class_parse 的 _parse_go_struct 处理 (类路径).
        """
        stack: list[tuple[_TreeNode, str | None]] = [(node, class_name)]
        while stack:
            current, cur_class = stack.pop()
            if current.type == "function_declaration":
                self._handle_function_declaration(current, lines, result, cur_class)
                continue
            for child in current.children:
                stack.append((child, cur_class))

    def _handle_function_declaration(
        self,
        node: _TreeNode,
        lines: list[str],
        result: list[FunctionInfo],
        class_name: str | None,
    ) -> None:
        """处理 function_declaration 节点 (方法级 helper, 内部 append result).

        Args:
            node: function_declaration 节点
            lines: 源码行
            result: 累积目标列表
            class_name: 类名
        """
        info = self._parse_go_function(node, lines, class_name)
        if info:
            result.append(info)

    def _parse_go_function(self, node: _TreeNode, lines: list[str], class_name: str | None) -> FunctionInfo | None:
        """Parse a Go function node."""
        name = self._get_child_name(node, lines) or "<unknown>"
        params: list[str] = []

        for child in node.children:
            if child.type == "parameter_list":
                for param in child.children:
                    if param.type == "parameter_declaration":
                        for sub in param.children:
                            if sub.type == "identifier":
                                params.append(self._get_text(sub, lines))

        return FunctionInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            params=params,
            decorators=[],
            return_type=None,
            docstring=None,
            body_lines=node.end_point[0] - node.start_point[0],
            complexity=1,
            is_method=class_name is not None,
            class_name=class_name,
        )

    def _walk_generic_functions(
        self,
        node: _TreeNode,
        language: str,
        lines: list[str],
        result: list[FunctionInfo],
        class_name: str | None,
    ) -> None:
        """Generic function extraction (Phase 33b-7 fix, ADR-048: 迭代化).

        Look for common patterns.
        """
        func_patterns = {
            "function_definition",
            "function_item",
            "function_declaration",
            "method_definition",
        }
        stack: list[tuple[_TreeNode, str | None]] = [(node, class_name)]
        while stack:
            current, cur_class = stack.pop()
            if current.type in func_patterns:
                name = self._get_child_name(current, lines) or "<unknown>"
                result.append(
                    FunctionInfo(
                        name=name,
                        line=current.start_point[0] + 1,
                        col=current.start_point[1],
                        end_line=current.end_point[0] + 1,
                        params=[],
                        decorators=[],
                        return_type=None,
                        docstring=None,
                        body_lines=current.end_point[0] - current.start_point[0],
                        complexity=1,
                        is_method=cur_class is not None,
                        class_name=cur_class,
                    )
                )
                continue
            for child in current.children:
                stack.append((child, cur_class))


class _FunctionWalkers(_FunctionWalkersFront, _FunctionWalkersPart2):
    """前半（_ast_walkers_functions）与后半（_FunctionWalkersPart2）组合的完整函数域混入（ADR-104）。"""


class _ClassWalkers(_ClassWalkersBase, _FunctionWalkersPart2):
    """类域子模块原类（继承 Front）再混入后半函数方法，方法集与原完整链等价（ADR-104 方案 B）。"""


__all__ = [
    "ASTNode",
    "Any",
    "ClassInfo",
    "FunctionInfo",
    "ImportInfo",
    "Path",
    "_ClassWalkers",
    "_ClassWalkersBase",
    "_FunctionWalkers",
    "_FunctionWalkersFront",
    "_FunctionWalkersPart2",
    "_ImportWalkers",
    "_TreeNode",
    "_calculate_body_lines",
    "_common_detect_language",
    "_count_nodes",
    "_estimate_complexity_static",
    "_extract_decorators",
    "_extract_docstring_static",
    "_extract_return_type",
    "_get_text_static",
    "_parse_function_parameters",
]
