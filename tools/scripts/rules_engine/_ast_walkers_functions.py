"""ASTParser 私有 walk/parse 方法 mixin 子模块（ADR-104 拆分）。

类体自 _ast_walkers.py 逐字迁入，行为不变。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._ast_utils import (
    _calculate_body_lines,
    _estimate_complexity_static,
    _extract_decorators,
    _extract_docstring_static,
    _extract_return_type,
    _parse_function_parameters,
)
from ._ast_walkers_imports import _ImportWalkers
from .ast_nodes import ClassInfo, FunctionInfo, _TreeNode

__all__ = ["_FunctionWalkersFront"]


class _FunctionWalkersFront(_ImportWalkers):
    """函数提取前半私有方法（Python/JS/TS 与分发，Rust/Go/通用在门面后半类）。"""

    if TYPE_CHECKING:
        # 后半混入（门面 _FunctionWalkersPart2）方法声明：组合后由其真实实现提供，
        # 仅供静态类型检查识别自调用（ADR-104 方案 B），运行期类体不含此四名。
        def _walk_rust_functions(
            self, node: _TreeNode, lines: list[str], result: list[FunctionInfo], class_name: str | None
        ) -> None: ...

        def _walk_go_functions(
            self, node: _TreeNode, lines: list[str], result: list[FunctionInfo], class_name: str | None
        ) -> None: ...

        def _walk_generic_functions(
            self, node: _TreeNode, language: str, lines: list[str], result: list[FunctionInfo], class_name: str | None
        ) -> None: ...

        def _parse_rust_function(
            self, node: _TreeNode, lines: list[str], class_name: str | None
        ) -> FunctionInfo | None: ...

    # 这些语言的提取委托给 parsers/registry 的专用解析器（含类方法归属、基类收集）
    _REGISTRY_DELEGATED_LANGUAGES = frozenset({"java", "csharp", "kotlin", "swift", "php", "ruby", "cpp"})

    def _registry_parse(self, tree_root: _TreeNode, language: str) -> tuple[list[FunctionInfo], list[ClassInfo]] | None:
        """尝试用 parsers/registry 专用解析器提取；语言未注册返回 None。"""
        try:
            from tools.scripts.rules_engine.parsers.registry import get_registry_parser

            reg = get_registry_parser(language)
            if reg is None:
                return None
            return reg.parse(tree_root, [])
        except Exception:  # noqa: BLE001 -- 注册表专用解析器/import 动态边界，失败返 None 回退通用提取
            return None

    def _extract_functions(self, node: _TreeNode, language: str, lines: list[str]) -> list[FunctionInfo]:
        """Extract functions from AST node."""
        if language in self._REGISTRY_DELEGATED_LANGUAGES:
            delegated = self._registry_parse(node, language)
            if delegated is not None:
                return delegated[0]
        functions: list[FunctionInfo] = []
        self._walk_functions(node, language, lines, functions, None)
        return functions

    def _walk_functions(
        self,
        node: _TreeNode,
        language: str,
        lines: list[str],
        result: list[FunctionInfo],
        class_name: str | None,
    ) -> None:
        """Recursively walk AST to find functions."""
        if language == "python":
            self._walk_python_functions(node, lines, result, class_name)
        elif language in ("javascript", "typescript"):
            self._walk_js_functions(node, lines, result, class_name)
        elif language == "rust":
            self._walk_rust_functions(node, lines, result, class_name)
        elif language == "go":
            self._walk_go_functions(node, lines, result, class_name)
        else:
            self._walk_generic_functions(node, language, lines, result, class_name)

    def _walk_python_functions(
        self,
        node: _TreeNode,
        lines: list[str],
        result: list[FunctionInfo],
        class_name: str | None,
    ) -> None:
        """Walk Python AST for function definitions (Phase 33b-7 fix, ADR-048).

        迭代化: 用栈替代纯递归, 避免深度 binary_expression (如 1+1+1+... * 1000)
        触发 RecursionError. 语义保持: 先访问父节点, 后访问子节点.
        """
        func_types = {"function_definition", "async_function_definition"}
        # 用列表作栈: [node_to_visit]
        # 单元素 stack 比 deque 简单, 不需要 maxlen
        stack: list[_TreeNode] = [node]
        while stack:
            current = stack.pop()
            if current.type in func_types:
                info = self._parse_python_function(current, lines, class_name)
                if info:
                    result.append(info)
                # Don't recurse into nested functions for class methods
                continue
            # 追加 children 到栈. 使用 reversed 让遍历顺序与原 for 一致 (depth-first)
            stack.extend(reversed(current.children))

    def _parse_python_function(self, node: _TreeNode, lines: list[str], class_name: str | None) -> FunctionInfo | None:
        """Parse a Python function definition node."""
        name_node = None
        params_node = None
        is_async = node.type == "async_function_definition"

        for child in node.children:
            if child.type == "identifier":
                name_node = child
            elif child.type == "parameters":
                params_node = child

        if name_node is None or params_node is None:
            return None

        name = self._get_text(name_node, lines)
        params = _parse_function_parameters(params_node, lines)
        return_type = _extract_return_type(node, lines)
        decorators = _extract_decorators(node, lines)
        docstring = _extract_docstring_static(node, lines)
        body_lines = _calculate_body_lines(node)

        return FunctionInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            params=params,
            decorators=decorators,
            return_type=return_type,
            docstring=docstring,
            body_lines=body_lines,
            complexity=_estimate_complexity_static(node, lines),
            is_async=is_async,
            is_method=class_name is not None,
            class_name=class_name,
        )

    def _walk_js_functions(
        self,
        node: _TreeNode,
        lines: list[str],
        result: list[FunctionInfo],
        class_name: str | None,
    ) -> None:
        """Walk JS/TS AST for function definitions (Phase 33b-7 fix, ADR-048: 迭代化).

        栈元素: (node, class_name) - class 内部成员使用 inner class_name.
        """
        func_types = {
            "function_declaration",
            "function",
            "arrow_function",
            "method_definition",
        }
        stack: list[tuple[_TreeNode, str | None]] = [(node, class_name)]
        while stack:
            current, cur_class = stack.pop()
            if current.type in func_types:
                info = self._parse_js_function(current, lines, cur_class)
                if info:
                    result.append(info)
                continue

            if current.type == "class_declaration":
                class_name_inner = self._get_child_name(current, lines)
                for child in current.children:
                    if child.type == "class_body":
                        # class_body 成员使用 inner class_name
                        for member in child.children:
                            stack.append((member, class_name_inner))
                continue

            # 默认: children 使用当前 class_name
            for child in current.children:
                stack.append((child, cur_class))

    def _parse_js_function(self, node: _TreeNode, lines: list[str], class_name: str | None) -> FunctionInfo | None:
        """Parse a JS/TS function node."""
        name = self._get_child_name(node, lines) or "<anonymous>"
        params: list[str] = []

        for child in node.children:
            if child.type == "formal_parameters":
                for param in child.children:
                    if param.type in (
                        "identifier",
                        "required_parameter",
                        "optional_parameter",
                    ):
                        param_name = self._get_child_name(param, lines)
                        if param_name:
                            params.append(param_name)

        body_start = node.start_point[0]
        body_end = node.end_point[0]

        return FunctionInfo(
            name=name,
            line=node.start_point[0] + 1,
            col=node.start_point[1],
            end_line=node.end_point[0] + 1,
            params=params,
            decorators=[],
            return_type=None,
            docstring=None,
            body_lines=body_end - body_start,
            complexity=1,
            is_method=class_name is not None,
            class_name=class_name,
        )
