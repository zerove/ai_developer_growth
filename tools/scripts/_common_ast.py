"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.scripts.rules_engine.ast_nodes import _TreeNode


def child_by_type(node: _TreeNode, node_type: str) -> _TreeNode | None:
    """Return first direct child of the given type."""
    for child in node.children:
        if child.type == node_type:
            return child
    return None


def find_first(node: _TreeNode, node_type: str) -> _TreeNode | None:
    """Return first node of the given type via DFS (self inclusive)."""
    if node.type == node_type:
        return node
    for child in node.children:
        found = find_first(child, node_type)
        if found:
            return found
    return None


def find_first_at_depth(node: _TreeNode, node_type: str, max_depth: int) -> _TreeNode | None:
    """Return first node of the given type via DFS, bounded by max_depth."""
    if node.type == node_type:
        return node
    if max_depth <= 0:
        return None
    for child in node.children:
        found = find_first_at_depth(child, node_type, max_depth - 1)
        if found:
            return found
    return None


def node_text(node: _TreeNode | None) -> str:
    """Extract text from a tree-sitter node; None-safe ("" for None text/node)."""
    if node is None:
        return ""
    text: bytes | str | None = node.text
    if text is None:
        return ""
    return text.decode("utf-8", errors="replace") if isinstance(text, bytes) else str(text)
