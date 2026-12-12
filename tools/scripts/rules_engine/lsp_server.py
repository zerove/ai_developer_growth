"""LSP Server for ADG Governance rules engine.

Provides IDE diagnostics for supported languages using the Language Server Protocol.
Requires: pip install lsprotocol pygls

Usage:
    python -m tools.scripts.rules_engine.lsp_server

Supported features:
- Diagnostics (real-time code quality feedback)
- Hover (rule documentation on hover)
- Code actions (quick-fix suggestions)
"""

from __future__ import annotations

# mypy: disable-error-code="untyped-decorator"
import re
import sys
from pathlib import Path
from typing import Any, cast

from tools.scripts.rules_engine._lsp_metadata import EXT_LANG_MAP as EXT_LANG_MAP
from tools.scripts.rules_engine._lsp_metadata import LANG_MAP as LANG_MAP
from tools.scripts.rules_engine._lsp_metadata import _create_code_action as _create_code_action
from tools.scripts.rules_engine.logger import logger
from tools.scripts.rules_engine.regex_cache import guard_pattern

try:
    from pygls.lsp.server import LanguageServer
    from pygls.lsp.types import (
        CodeAction,
        CodeActionParams,
        Diagnostic,
        DiagnosticSeverity,
        DidChangeTextDocumentParams,
        DidOpenTextDocumentParams,
        Hover,
        HoverParams,
        Position,
        Range,
    )

    HAS_PYGLS = True
except ImportError:
    HAS_PYGLS = False


def _map_severity(severity: str) -> int:
    """Map rule severity to LSP DiagnosticSeverity."""
    if not HAS_PYGLS:
        return 1
    mapping = {
        "error": DiagnosticSeverity.Error,
        "warning": DiagnosticSeverity.Warning,
        "info": DiagnosticSeverity.Information,
    }
    return cast(int, mapping.get(severity, DiagnosticSeverity.Information))


def _text_to_range(text: str, pattern: str, line_offset: int = 0) -> Range | None:
    """Find pattern in text and return LSP Range."""
    if not HAS_PYGLS:
        return None
    # pattern 来自 anti_patterns 规则 (PR 场景可被贡献者控制), 未守卫直接匹配
    # 可被 (a|aa)+$ 之类结构挂死编辑器进程
    if guard_pattern(pattern, "lsp/_text_to_range"):
        return None
    for match in re.finditer(pattern, text, re.MULTILINE):
        start_line = text[: match.start()].count("\n") + line_offset
        start_col = match.start() - text.rfind("\n", 0, match.start()) - 1
        end_line = text[: match.end()].count("\n") + line_offset
        end_col = match.end() - text.rfind("\n", 0, match.end()) - 1
        return Range(
            start=Position(line=start_line, character=max(0, start_col)),
            end=Position(line=end_line, character=max(0, end_col)),
        )
    return None


def _diagnostics_for_rule(content: str, rule: dict[str, Any]) -> list[Diagnostic]:
    """单条规则命中的 diagnostics。pattern 非法或疑似灾难性回溯时返回空。"""
    pattern = rule.get("pattern", "")
    if not pattern:
        return []
    if guard_pattern(pattern, "lsp/_check_document"):
        return []
    try:
        found = []
        for match in re.finditer(pattern, content, re.MULTILINE):
            start_line = content[: match.start()].count("\n")
            start_col = match.start() - (content.rfind("\n", 0, match.start()) + 1)
            end_line = content[: match.end()].count("\n")
            end_col = match.end() - (content.rfind("\n", 0, match.end()) + 1)
            found.append(
                Diagnostic(
                    range=Range(
                        start=Position(line=start_line, character=max(0, start_col)),
                        end=Position(line=end_line, character=max(0, end_col)),
                    ),
                    message=rule.get("message", "Code quality issue"),
                    severity=_map_severity(rule.get("severity", "warning")),
                    source="adg-governance",
                    code=rule.get("id", ""),
                    code_description={"href": ""} if rule.get("fix_hint") else None,
                )
            )
    except re.error:
        return []
    return found


def _check_document(content: str, language: str) -> list[Diagnostic]:
    """Check a document against language rules and return diagnostics."""
    if not HAS_PYGLS:
        return []

    try:
        from tools.scripts._common import rules_dir

        from .rule_loader import load_rules_for_language
    except ImportError:
        return []

    try:
        rules = load_rules_for_language(language, rules_dir())
    except Exception:  # noqa: BLE001 -- 规则加载为动态边界（ImportError 已单独处理），失败返空诊断
        return []

    diagnostics: list[Diagnostic] = []
    anti_patterns = rules.get("anti_patterns", [])

    for rule in anti_patterns:
        diagnostics.extend(_diagnostics_for_rule(content, rule))

    return diagnostics


def _setup_did_open(server: LanguageServer) -> None:
    """Set up textDocument/didOpen handler."""

    @server.feature("textDocument/didOpen")
    def did_open(params: DidOpenTextDocumentParams) -> None:
        """Check document on open."""
        _publish_diagnostics(server, params.text_document.uri)


def _setup_did_change(server: LanguageServer) -> None:
    """Set up textDocument/didChange handler."""

    @server.feature("textDocument/didChange")
    def did_change(params: DidChangeTextDocumentParams) -> None:
        """Check document on change."""
        _publish_diagnostics(server, params.text_document.uri)


def _get_rule_for_line(line: str, lang: str) -> dict[str, Any] | None:
    """Get matching rule for a line of code."""
    try:
        from tools.scripts._common import rules_dir

        from .rule_loader import load_rules_for_language

        rules = load_rules_for_language(lang, rules_dir())
        for rule in rules.get("anti_patterns", []):
            if not isinstance(rule, dict):
                continue
            pattern = rule.get("pattern", "")
            if not pattern or guard_pattern(pattern, "lsp/_get_rule_for_line"):
                continue
            if re.search(str(pattern), line):
                return rule
    except Exception as exc:  # noqa: BLE001 -- 规则查找含动态导入与正则编译，失败记 debug 后返 None
        logger.debug(f"规则查找失败: {exc}")
    return None


def _setup_hover(server: LanguageServer) -> None:
    """Set up textDocument/hover handler."""

    @server.feature("textDocument/hover")
    def hover(params: HoverParams) -> Hover | None:
        """Show rule info on hover."""
        document = server.workspace.get_document(params.text_document.uri)
        content = document.source
        lines = content.splitlines()
        line = lines[params.position.line] if params.position.line < len(lines) else ""

        ext = Path(params.text_document.uri).suffix.lower()
        lang = EXT_LANG_MAP.get(ext)
        if not lang:
            return None

        rule = _get_rule_for_line(line, lang)
        if rule:
            md = f"### {rule.get('name', '')}\n\n"
            md += f"**Rule ID:** `{rule.get('id', '')}`\n\n"
            md += f"**Severity:** {rule.get('severity', '')}\n\n"
            md += f"{rule.get('message', '')}\n\n"
            if rule.get("fix_hint"):
                md += f"**Fix:** {rule['fix_hint']}\n"
            return Hover(contents={"kind": "markdown", "value": md})
        return None


def _setup_code_actions(server: LanguageServer) -> None:
    """Set up textDocument/codeAction handler."""

    @server.feature("textDocument/codeAction")
    def code_actions(params: CodeActionParams) -> list[CodeAction]:
        """Provide quick-fix code actions."""
        document = server.workspace.get_document(params.text_document.uri)
        content = document.source
        diagnostics = params.context.diagnostics if params.context else []

        actions: list[CodeAction] = []
        for diag in diagnostics:
            if diag.source != "adg-governance" or not diag.code:
                continue
            rule_id = diag.code if isinstance(diag.code, str) else str(diag.code)

            try:
                from tools.scripts._common import rules_dir

                from .rule_loader import load_rules_for_language

                ext = Path(params.text_document.uri).suffix.lower()
                lang = EXT_LANG_MAP.get(ext)
                if not lang:
                    continue
                rules = load_rules_for_language(lang, rules_dir())
                lines = content.splitlines()
                for rule in rules.get("anti_patterns", []):
                    if rule.get("id") == rule_id and rule.get("fix_hint"):
                        line_text = lines[diag.range.start.line] if diag.range.start.line < len(lines) else ""
                        actions.append(_create_code_action(rule, diag, line_text, params.text_document.uri))
                        break
            except (FileNotFoundError, PermissionError) as exc:
                logger.debug(f"文件访问错误: {exc}")

        return actions


def create_server() -> Any:
    """Create and configure the ADG LSP server."""
    if not HAS_PYGLS:
        logger.info("Error: pygls required. Install: pip install pygls", file=sys.stderr)
        sys.exit(1)

    server = LanguageServer("adg-governance", "v1.0")

    _setup_did_open(server)
    _setup_did_change(server)
    _setup_hover(server)
    _setup_code_actions(server)

    return server


def _publish_diagnostics(server: LanguageServer, uri: str) -> None:
    """Publish diagnostics for a document."""
    try:
        document = server.workspace.get_document(uri)
        content = document.source
    except Exception:  # noqa: BLE001 -- pygls workspace 文档获取为外部边界，失败静默返回
        return

    ext = Path(uri).suffix.lower()
    lang = EXT_LANG_MAP.get(ext)

    if not lang:
        return

    diagnostics = _check_document(content, lang)
    server.publish_diagnostics(uri, diagnostics)


def main() -> None:
    """Start the ADG LSP server."""
    if not HAS_PYGLS:
        logger.info("Error: pygls required. Install: pip install pygls", file=sys.stderr)
        sys.exit(1)

    server = create_server()
    server.start_io()


if __name__ == "__main__":
    main()
