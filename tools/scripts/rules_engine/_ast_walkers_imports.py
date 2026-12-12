"""ASTParser 私有 walk/parse 方法 mixin 子模块（ADR-104 拆分）。

类体自 _ast_walkers.py 逐字迁入，行为不变。
"""

from __future__ import annotations

from pathlib import Path

from tools.scripts._common import detect_language as _common_detect_language

from ._ast_utils import (
    _count_nodes,
    _get_text_static,
)
from .ast_nodes import ASTNode, ImportInfo, _TreeNode

__all__ = ["_ImportWalkers"]


class _ImportWalkers:
    """import/globals/error 提取与通用工具私有方法。"""

    def _extract_imports(self, node: _TreeNode, language: str) -> list[ImportInfo]:
        """Extract import statements."""
        imports: list[ImportInfo] = []
        self._walk_imports(node, language, imports)
        return imports

    def _parse_python_import(self, node: _TreeNode) -> ImportInfo | None:
        """解析 Python import 语句 (V2.21 P5-43 拆分: 抽 _parse_import_statement + _parse_import_from_statement)."""
        if node.type == "import_statement":
            return self._parse_import_statement(node)
        if node.type == "import_from_statement":
            return self._parse_import_from_statement(node)
        return None

    def _parse_import_statement(self, node: _TreeNode) -> ImportInfo:
        """解析 import X (含 aliased) (模块级 helper, Phase 33b-5 fix).

        ADR-046: 原实现误取 children[0]='import' 关键字作 module.
        现收集首个 dotted_name 或 aliased_import 原始名为 module, 后续为 names.

        Args:
            node: import_statement 节点

        Returns:
            ImportInfo 实例
        """
        module = ""
        names: list[str] = []
        for child in node.children:
            if child.type == "dotted_name":
                name = self._get_text(child, [])
                if not module:
                    module = name
                else:
                    names.append(name)
            elif child.type == "aliased_import":
                # aliased_import 'a as b' -> 首个 identifier/dotted_name 是原始名
                # tree-sitter 中 'a' 是 dotted_name, 'b' 是 identifier
                for sub in child.children:
                    if sub.type in ("identifier", "dotted_name"):
                        name = self._get_text(sub, [])
                        if not module:
                            module = name
                        else:
                            names.append(name)
                        break
        return ImportInfo(module=module, names=names, line=node.start_point[0] + 1, is_from=False, level=0)

    def _parse_import_from_statement(self, node: _TreeNode) -> ImportInfo:
        """解析 from X import Y (含 relative + aliased) (Phase 33b-5 fix, ADR-046).

        委托 _extract_from_components 抽取 level/dotted_names/names/relative_seen,
        再由 _assemble_from_import 组装为 ImportInfo.
        """
        level, dotted_names, names, relative_seen = self._extract_from_components(node)
        return self._assemble_from_import(
            dotted_names=dotted_names,
            names=names,
            relative_seen=relative_seen,
            level=level,
            line=node.start_point[0] + 1,
        )

    def _extract_from_components(self, node: _TreeNode) -> tuple[int, list[str], list[str], bool]:
        """从 from_statement 抽取 4 组件 (模块级 helper, ADR-046)."""
        level = 0
        dotted_names: list[str] = []
        names: list[str] = []
        relative_seen = False
        for child in node.children:
            if child.type == "relative_import":
                level = child.text.count(b".") if isinstance(child.text, bytes) else str(child.text).count(".")
                relative_seen = True
            elif child.type == "dotted_name":
                dotted_names.append(self._get_text(child, []))
            elif child.type == "aliased_import":
                for sub in child.children:
                    if sub.type in ("identifier", "dotted_name"):
                        names.append(self._get_text(sub, []))
                        break
        return level, dotted_names, names, relative_seen

    def _assemble_from_import(
        self,
        dotted_names: list[str],
        names: list[str],
        relative_seen: bool,
        level: int,
        line: int,
    ) -> ImportInfo:
        """组装 from_import ImportInfo (模块级 helper, ADR-046)."""
        if not dotted_names:
            return ImportInfo(module="", names=names, line=line, is_from=True, level=level)
        if relative_seen:
            # relative: dotted_names 全是 names (relative_import 自带 ..pkg)
            return ImportInfo(module="", names=dotted_names + names, line=line, is_from=True, level=level)
        # from X import Y[, Z]: dotted_names[0]=X, 后续=Y, Z
        return ImportInfo(
            module=dotted_names[0],
            names=dotted_names[1:] + names,
            line=line,
            is_from=True,
            level=level,
        )

    def _parse_js_import(self, node: _TreeNode) -> ImportInfo | None:
        """解析 JavaScript/TypeScript import 语句。"""
        if node.type == "import_statement":
            return ImportInfo(
                module=self._get_text(node, []),
                names=[],
                line=node.start_point[0] + 1,
                is_from=True,
                level=0,
            )
        return None  # import_clause 由父节点处理

    def _walk_imports(self, node: _TreeNode, language: str, result: list[ImportInfo]) -> None:
        """Walk AST for import statements (Phase 33b-7 fix, ADR-048).

        迭代化: 用栈替代纯递归, 避免深度 binary_expression 触发 RecursionError.
        保持原 'already-parsed imports' 跳过逻辑 (不递归进入 import_statement 内部).
        """
        stack: list[_TreeNode] = [node]
        while stack:
            current = stack.pop()
            if language == "python":
                info = self._parse_python_import(current)
                if info:
                    result.append(info)
            elif language in ("javascript", "typescript"):
                info = self._parse_js_import(current)
                if info:
                    result.append(info)

            # already-parsed imports 不递归进入内部
            if language == "python" and current.type in (
                "import_statement",
                "import_from_statement",
            ):
                continue
            # 追加 children 到栈
            stack.extend(reversed(current.children))

    def _extract_globals(self, node: _TreeNode, language: str) -> list[ASTNode]:
        """Extract module-level variable assignments."""
        globals_: list[ASTNode] = []
        if language == "python":
            self._walk_python_globals(node, globals_)
        return globals_

    def _walk_python_globals(self, node: _TreeNode, result: list[ASTNode]) -> None:
        """Walk Python AST for global assignments."""
        if node.type == "module":
            for child in node.children:
                if child.type == "expression_statement":
                    for expr in child.children:
                        if expr.type == "assignment":
                            name_node = expr.children[0] if expr.children else None
                            if name_node and name_node.type == "identifier":
                                result.append(
                                    ASTNode(
                                        type="global_var",
                                        name=self._get_text(name_node, []),
                                        line=child.start_point[0] + 1,
                                        col=child.start_point[1],
                                        end_line=child.end_point[0] + 1,
                                        end_col=child.end_point[1],
                                    )
                                )

    def _find_error_nodes(self, node: _TreeNode) -> list[ASTNode]:
        """Find ERROR nodes in AST (syntax errors).

        Phase 33b-7 fix (ADR-048): 迭代化避免深度 binary_expression 触发 RecursionError.
        """
        errors: list[ASTNode] = []
        stack: list[_TreeNode] = [node]
        while stack:
            current = stack.pop()
            if current.type == "ERROR":
                errors.append(
                    ASTNode(
                        type="ERROR",
                        name=str(current.text[:50]) if hasattr(current, "text") else "",
                        line=current.start_point[0] + 1,
                        col=current.start_point[1],
                        end_line=current.end_point[0] + 1,
                        end_col=current.end_point[1],
                    )
                )
            stack.extend(reversed(current.children))
        return errors

    def _get_text(self, node: _TreeNode, lines: list[str] | None = None) -> str:
        """Get text content of a node (委托静态实现，保持 API 兼容)."""
        return _get_text_static(node, lines or [])

    def _get_child_name(self, node: _TreeNode, lines: list[str]) -> str | None:
        """Get the 'name' child of a node."""
        for child in node.children:
            if child.type == "identifier":
                return self._get_text(child, lines)
        return None

    def _count_nodes(self, node: _TreeNode) -> int:
        """Count total nodes in AST (ADR-048 迭代化, 实现在 _ast_utils)."""
        return _count_nodes(node)

    def _detect_language(self, filepath: Path) -> str:
        """Detect language from file extension (ADR-092: 委托 _common.detect_language)."""
        return _common_detect_language(filepath) or "unknown"
