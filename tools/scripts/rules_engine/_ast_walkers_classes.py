"""ASTParser 私有 walk/parse 方法 mixin 子模块（ADR-104 拆分）。

类体自 _ast_walkers.py 逐字迁入，行为不变。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ._ast_utils import (
    _extract_docstring_static,
)
from ._ast_walkers_functions import _FunctionWalkersFront
from .ast_nodes import ClassInfo, FunctionInfo, _TreeNode

__all__ = ["_ClassWalkers"]


class _ClassWalkers(_FunctionWalkersFront):
    """类提取相关私有方法。"""

    if TYPE_CHECKING:
        # 后半函数混入（门面 _FunctionWalkersPart2）方法声明：组合后由其真实实现提供（方案 B）。
        def _parse_rust_function(
            self, node: _TreeNode, lines: list[str], class_name: str | None
        ) -> FunctionInfo | None: ...

    def _extract_classes(self, node: _TreeNode, language: str, lines: list[str]) -> list[ClassInfo]:
        """Extract class definitions."""
        if language in self._REGISTRY_DELEGATED_LANGUAGES:
            delegated = self._registry_parse(node, language)
            if delegated is not None:
                return delegated[1]
        classes: list[ClassInfo] = []
        self._walk_classes(node, language, lines, classes)
        return classes

    def _walk_classes(self, node: _TreeNode, language: str, lines: list[str], result: list[ClassInfo]) -> None:
        """Walk AST for class definitions (Phase 33b-7 fix, ADR-048).

        V2.21 P5-45 拆分: 抽 _dispatch_class_parse.
        迭代化 (33b-7): 用栈替代纯递归, 避免深度 binary_expression 触发 RecursionError.
        """
        stack: list[_TreeNode] = [node]
        while stack:
            current = stack.pop()
            handled = self._dispatch_class_parse(current, language, lines, result)
            if handled:
                continue
            # 追加 children 到栈 (reversed 保持原 depth-first 顺序)
            stack.extend(reversed(current.children))

    def _dispatch_class_parse(self, node: _TreeNode, language: str, lines: list[str], result: list[ClassInfo]) -> bool:
        """按 language 分派 class 解析 (模块级 helper).

        Args:
            node: AST 节点
            language: 目标语言
            lines: 源码行
            result: 累积目标列表

        Returns:
            True 表示已处理 (找到匹配), False 表示未匹配需继续递归
        """
        handlers: dict[tuple[str, str], Any] = {
            ("python", "class_definition"): lambda: self._parse_python_class(node, lines),
            ("javascript", "class_declaration"): lambda: self._parse_js_class(node, lines),
            ("typescript", "class_declaration"): lambda: self._parse_js_class(node, lines),
            ("rust", "impl_item"): lambda: self._parse_rust_impl(node, lines),
            ("go", "type_declaration"): lambda: self._parse_go_struct(node, lines),
        }
        info = handlers.get((language, node.type))
        if info is None:
            return False
        parsed = info()
        if parsed:
            result.append(parsed)
        return True

    def _parse_python_class(self, node: _TreeNode, lines: list[str]) -> ClassInfo | None:
        """Parse Python class definition (V2.21 P5-42 拆分: 抽 _parse_class_bases + _parse_class_methods + _parse_class_decorators)."""
        name = self._get_child_name(node, lines) or "<unknown>"
        bases = self._parse_class_bases(node, lines)
        decorators = self._parse_class_decorators(node, lines)
        methods = self._parse_class_methods(node, lines)

        docstring = _extract_docstring_static(node, lines)

        return ClassInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            bases=bases,
            decorators=decorators,
            docstring=docstring,
            methods=methods,
            body_lines=node.end_point[0] - node.start_point[0],
        )

    def _parse_class_bases(self, node: _TreeNode, lines: list[str]) -> list[str]:
        """提取 class 基类 (方法级 helper).

        Args:
            node: class 节点
            lines: 源码行

        Returns:
            基类名列表
        """
        bases: list[str] = []
        for child in node.children:
            if child.type == "argument_list":
                for arg in child.children:
                    bases.append(self._get_text(arg, lines))
        return bases

    def _parse_class_methods(self, node: _TreeNode, lines: list[str]) -> list[FunctionInfo]:
        """提取 class 方法 (方法级 helper).

        Args:
            node: class 节点
            lines: 源码行

        Returns:
            FunctionInfo 列表
        """
        methods: list[FunctionInfo] = []
        for child in node.children:
            if child.type != "block":
                continue
            for stmt in child.children:
                if stmt.type in ("function_definition", "async_function_definition"):
                    method = self._parse_python_function(
                        stmt, lines, class_name=self._get_class_name_for_method(node, lines)
                    )
                    if method:
                        methods.append(method)
        return methods

    def _get_class_name_for_method(self, node: _TreeNode, lines: list[str]) -> str:
        """获取 class 名称 (方法级 helper, 用于 _parse_python_function 父类名).

        Args:
            node: class 节点
            lines: 源码行

        Returns:
            class 名称
        """
        return self._get_child_name(node, lines) or "<unknown>"

    def _parse_class_decorators(self, node: _TreeNode, lines: list[str]) -> list[str]:
        """提取 class 装饰器 (方法级 helper).

        Args:
            node: class 节点
            lines: 源码行

        Returns:
            装饰器列表
        """
        decorators: list[str] = []
        if node.parent and node.parent.type == "decorated_definition":
            for sibling in node.parent.children:
                if sibling.type == "decorator":
                    decorators.append(self._get_text(sibling, lines))
        return decorators

    def _parse_js_class(self, node: _TreeNode, lines: list[str]) -> ClassInfo | None:
        """Parse JS/TS class declaration."""
        name = self._get_child_name(node, lines) or "<anonymous>"
        bases: list[str] = []
        methods: list[FunctionInfo] = []

        for child in node.children:
            if child.type == "class_heritage":
                for expr in child.children:
                    if expr.type == "identifier":
                        bases.append(self._get_text(expr, lines))
            elif child.type == "class_body":
                for member in child.children:
                    method = self._parse_js_function(member, lines, name)
                    if method:
                        methods.append(method)

        return ClassInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            bases=bases,
            decorators=[],
            docstring=None,
            methods=methods,
            body_lines=node.end_point[0] - node.start_point[0],
        )

    def _parse_rust_impl(self, node: _TreeNode, lines: list[str]) -> ClassInfo | None:
        """Parse Rust impl block as a 'class'."""
        name = self._get_child_name(node, lines) or "<unknown>"
        methods: list[FunctionInfo] = []

        for child in node.children:
            if child.type == "declaration_list":
                for member in child.children:
                    if member.type == "function_item":
                        method = self._parse_rust_function(member, lines, name)
                        if method:
                            methods.append(method)

        return ClassInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            bases=[],
            decorators=[],
            docstring=None,
            methods=methods,
            body_lines=node.end_point[0] - node.start_point[0],
        )

    def _parse_go_struct(self, node: _TreeNode, lines: list[str]) -> ClassInfo | None:
        """Parse Go type_declaration containing a struct_type as a ClassInfo.

        Go 无 class 关键字: struct 是类等价物. 结构:
        type_declaration → type_spec → (type_identifier | struct_type).
        方法为 method_declaration 节点, 不在 struct 内部, 因此不提取 methods
        (方法关联由 _walk_go_functions 经 receiver 推导, 见 ADR-048 函数提取).
        """
        name = self._get_child_name(node, lines) or "<unknown>"
        has_struct = False
        for child in node.children:
            if child.type == "type_spec":
                for sub in child.children:
                    if sub.type == "struct_type":
                        has_struct = True

        if not has_struct:
            return None
        return ClassInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            bases=[],
            decorators=[],
            docstring=None,
            methods=[],
            body_lines=node.end_point[0] - node.start_point[0],
        )
