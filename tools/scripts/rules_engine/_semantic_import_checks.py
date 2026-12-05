"""SemanticChecker 的导入使用检查辅助。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .ast_parser import ImportInfo


@dataclass
class SemanticIssue:
    """A semantic issue found by analysis."""

    rule_id: str
    severity: str
    category: str
    file: str
    line: int
    message: str
    fix_hint: str
    context: dict[str, Any] = field(default_factory=dict)


def _check_from_import(filepath: str, imp: ImportInfo, content: str, issues: list[SemanticIssue]) -> None:
    """检查 from X import Y 中 Y 是否使用。"""
    if not imp.names:
        return
    for name in imp.names:
        if name not in content or content.count(name) <= 1:
            issues.append(
                SemanticIssue(
                    rule_id="unused-import",
                    severity="warning",
                    category="code_quality",
                    file=filepath,
                    line=imp.line,
                    message=f"Unused import: {name} from {imp.module}",
                    fix_hint=f"Remove 'from {imp.module} import {name}'",
                )
            )


def _check_module_import(filepath: str, imp: ImportInfo, content: str, issues: list[SemanticIssue]) -> None:
    """检查 import X 中 X.short 是否使用。"""
    if not imp.module:
        return
    module_short = imp.module.split(".")[-1]
    if module_short not in content or content.count(module_short) <= 1:
        issues.append(
            SemanticIssue(
                rule_id="unused-import",
                severity="warning",
                category="code_quality",
                file=filepath,
                line=imp.line,
                message=f"Unused import: {imp.module}",
                fix_hint=f"Remove 'import {imp.module}'",
            )
        )
