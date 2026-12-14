"""ADG LSP 服务器处理器实现（由 _lsp_server_class 委托调用）。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tools.lsp._lsp_server_class import AdgLanguageServer


def _code_action_impl(server: AdgLanguageServer, params: dict[str, Any]) -> list[dict[str, Any]]:
    """Handle textDocument/codeAction - return quick fixes."""
    if not server.config.get("enable_quick_fix", True):
        return []

    diagnostics = params.get("context", {}).get("diagnostics", [])
    actions: list[dict[str, Any]] = []

    for diag in diagnostics:
        if diag.get("source") != "adg":
            continue

        rule_id = diag.get("code", "")

        # Fix action
        actions.append(
            {
                "title": f'ADG: Auto-fix "{rule_id}"',
                "kind": "quickfix",
                "diagnostics": [diag],
                "command": {
                    "command": "adg.fix",
                    "title": "Apply Fix",
                    "arguments": [
                        params.get("textDocument", {}).get("uri", ""),
                        rule_id,
                    ],
                },
            }
        )

        # Suppress action
        actions.append(
            {
                "title": f'ADG: Suppress "{rule_id}"',
                "kind": "quickfix",
                "diagnostics": [diag],
                "command": {
                    "command": "adg.suppress",
                    "title": "Suppress Rule",
                    "arguments": [rule_id],
                },
            }
        )

    return actions


def _code_lens_impl(server: AdgLanguageServer, params: dict[str, Any]) -> list[dict[str, Any]]:
    """Handle textDocument/codeLens - show issue summary."""
    if not server.config.get("enable_code_lens", True):
        return []

    uri = params.get("textDocument", {}).get("uri", "")
    diagnostics = server._handle_diagnostic({"textDocument": {"uri": uri}})

    if not diagnostics:
        return []

    error_count = sum(1 for d in diagnostics if d.get("severity") == 1)
    warn_count = sum(1 for d in diagnostics if d.get("severity") == 2)

    summary = f"ADG: {len(diagnostics)} issues"
    if error_count:
        summary += f" ({error_count} errors)"
    if warn_count:
        summary += f" ({warn_count} warnings)"

    return [
        {
            "range": {
                "start": {"line": 0, "character": 0},
                "end": {"line": 0, "character": 0},
            },
            "command": {
                "title": summary,
                "command": "adg.showOutput",
            },
        }
    ]


def _hover_impl(server: AdgLanguageServer, params: dict[str, Any]) -> dict[str, Any] | None:
    """Handle textDocument/hover - show rule info on hover."""
    uri = params.get("textDocument", {}).get("uri", "")
    position = params.get("position", {})
    line = position.get("line", 0)

    # Get diagnostics for this line
    diagnostics = server._handle_diagnostic({"textDocument": {"uri": uri}})
    line_issues = [d for d in diagnostics if d["range"]["start"]["line"] == line]

    if not line_issues:
        return None

    # Build hover content
    lines = ["**ADG Governance Issues**\n"]
    for issue in line_issues[:5]:
        rule_id = issue.get("code", "")
        message = issue.get("message", "").split("\n")[0]
        lines.append(f"- `{rule_id}`: {message}")

    return {
        "contents": {
            "kind": "markdown",
            "value": "\n".join(lines),
        }
    }


def _workspace_symbol_impl(server: AdgLanguageServer, params: dict[str, Any]) -> list[dict[str, Any]]:
    """Handle workspace/symbol - list all rules."""
    query = params.get("query", "")
    symbols: list[dict[str, Any]] = []

    for lang in ["python", "javascript", "typescript", "rust", "go", "java"]:
        rules = server._get_rules(lang)
        for pattern in rules.get("anti_patterns", []):
            rule_id = pattern.get("id", "")
            if query and query.lower() not in rule_id.lower():
                continue
            symbols.append(
                {
                    "name": rule_id,
                    "kind": 12,  # Event
                    "location": {
                        "uri": f"file://{server.workspace_root}/rules/{lang}",
                        "range": {
                            "start": {"line": 0, "character": 0},
                            "end": {"line": 0, "character": 0},
                        },
                    },
                }
            )

    return symbols
