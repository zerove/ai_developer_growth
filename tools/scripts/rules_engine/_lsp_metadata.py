"""ADG LSP server 语言映射与 Code Action 构建。"""

from __future__ import annotations

import contextlib
from typing import Any

with contextlib.suppress(ImportError):
    from pygls.lsp.types import CodeAction, CodeActionKind, Diagnostic, Position, Range, TextEdit

LANG_MAP = {
    "python": "python",
    "javascript": "javascript",
    "typescript": "typescript",
    "rust": "rust",
    "java": "java",
    "csharp": "csharp",
    "go": "go",
    "kotlin": "kotlin",
    "swift": "swift",
}

EXT_LANG_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".rs": "rust",
    ".java": "java",
    ".cs": "csharp",
    ".go": "go",
    ".kt": "kotlin",
    ".swift": "swift",
}


def _create_code_action(rule: dict[str, Any], diag: Diagnostic, line_text: str, uri: str) -> CodeAction:
    """Create a code action for a rule fix."""
    return CodeAction(
        title=f"Fix: {rule.get('name', rule.get('id', ''))}",
        kind=CodeActionKind.QuickFix,
        diagnostics=[diag],
        edit={
            "changes": {
                uri: [
                    TextEdit(
                        range=Range(
                            start=Position(line=diag.range.start.line, character=0),
                            end=Position(line=diag.range.end.line, character=len(line_text)),
                        ),
                        new_text=line_text,  # Placeholder - actual fix requires pattern matching
                    )
                ]
            }
        },
    )
