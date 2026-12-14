"""ADG LSP 服务器类实现（由 tools.lsp.server 门面重导出）。"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from tools.lsp._lsp_handlers import (
    _code_action_impl as _code_action_impl,
)
from tools.lsp._lsp_handlers import (
    _code_lens_impl as _code_lens_impl,
)
from tools.lsp._lsp_handlers import (
    _hover_impl as _hover_impl,
)
from tools.lsp._lsp_handlers import (
    _workspace_symbol_impl as _workspace_symbol_impl,
)
from tools.lsp._lsp_helpers import _content_hash

# Supported file extensions
SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".c": "c",
    ".cpp": "cpp",
    ".cs": "csharp",
    ".h": "c",
    ".hh": "cpp",
    ".hpp": "cpp",
    ".dart": "dart",
    ".scala": "scala",
}


def _facade() -> Any:
    """取门面模块（tools.lsp.server），补丁面经门面名解析（ADR-103/110 模式）。"""
    return sys.modules["tools.lsp.server"]


def _issues_to_diagnostics(issues: Iterable[Any]) -> list[dict[str, Any]]:
    """将检查问题转换为 LSP 诊断结构。"""
    severity_map: dict[str, int] = {"error": 1, "warning": 2, "info": 3}
    diagnostics: list[dict[str, Any]] = []
    for issue in issues:
        diagnostics.append(
            {
                "range": {
                    "start": {
                        "line": max(0, issue.line - 1),
                        "character": max(0, issue.column - 1),
                    },
                    "end": {
                        "line": max(0, issue.line - 1),
                        "character": issue.column + 80,
                    },
                },
                "severity": severity_map.get(issue.severity, 2),
                "code": issue.rule_id,
                "source": "adg",
                "message": f"[{issue.rule_id}] {issue.message}\nFix: {issue.fix_hint}",
                "data": {"category": issue.category, "fix_hint": issue.fix_hint},
            }
        )
    return diagnostics


class AdgLanguageServer:
    """Lightweight LSP server that speaks JSON-RPC over stdio."""

    def __init__(self) -> None:
        self.workspace_root: str = "."
        self.documents: dict[str, str] = {}
        self.rules_cache: dict[str, dict[str, Any]] = {}
        self.config: dict[str, Any] = {
            "severity_filter": "warning",
            "enable_on_save": True,
            "enable_code_lens": True,
            "enable_quick_fix": True,
            "trend_enabled": False,
            "exclude_patterns": ["node_modules", ".git", "target", "__pycache__"],
        }
        self._request_id: int = 0
        # 增量诊断缓存: uri -> (content_hash, diagnostics)。内容变化即失效，
        # 命中时直接返回缓存结果，避免 didChange 后重复跑整文件检查。
        self._diagnostic_cache: dict[str, tuple[str, list[dict[str, Any]]]] = {}

    def handle_request(self, method: str, params: dict[str, Any]) -> Any:
        """Route incoming LSP requests."""
        handlers: dict[str, Any] = {
            "initialize": self._handle_initialize,
            "initialized": lambda p: {},
            "textDocument/didOpen": self._handle_did_open,
            "textDocument/didChange": self._handle_did_change,
            "textDocument/didSave": self._handle_did_save,
            "textDocument/didClose": self._handle_did_close,
            "textDocument/diagnostic": self._handle_diagnostic,
            "textDocument/codeAction": self._handle_code_action,
            "textDocument/codeLens": self._handle_code_lens,
            "textDocument/hover": self._handle_hover,
            "workspace/didChangeConfiguration": self._handle_config_change,
            "workspace/symbol": self._handle_workspace_symbol,
        }

        handler = handlers.get(method)
        if handler:
            return handler(params)
        return None

    def _handle_initialize(self, params: dict[str, Any]) -> dict[str, Any]:
        """Handle initialize request."""
        if "rootUri" in params:
            self.workspace_root = params["rootUri"] or "."
        elif "rootPath" in params:
            self.workspace_root = params["rootPath"] or "."

        # Load project config
        root_path = Path(self.workspace_root.replace("file://", ""))
        if root_path.exists():
            project_config = _facade().load_project_config(root_path)
            if project_config:
                self.config.update(project_config)

        return {
            "capabilities": {
                "textDocumentSync": {
                    "openClose": True,
                    "change": 2,  # Incremental
                    "save": {"includeText": True},
                },
                "codeActionProvider": {
                    "codeActionKinds": ["quickfix"],
                },
                "codeLensProvider": {"resolveProvider": False},
                "hoverProvider": True,
                "diagnosticProvider": {
                    "interFileDependencies": False,
                    "workspaceDiagnostics": False,
                },
            }
        }

    def _handle_did_open(self, params: dict[str, Any]) -> None:
        """Handle textDocument/didOpen."""
        text_doc = params.get("textDocument", {})
        uri = text_doc.get("uri", "")
        self.documents[uri] = text_doc.get("text", "")
        self._diagnostic_cache.pop(uri, None)

    def _handle_did_change(self, params: dict[str, Any]) -> None:
        """Handle textDocument/didChange."""
        uri = params.get("textDocument", {}).get("uri", "")
        content_changes = params.get("contentChanges", [])
        if content_changes:
            self.documents[uri] = content_changes[-1].get("text", "")
        self._diagnostic_cache.pop(uri, None)

    def _handle_did_save(self, params: dict[str, Any]) -> None:
        """Handle textDocument/didSave."""
        # 保存后内容可能变化（磁盘为准），失效该文档的诊断缓存
        uri = params.get("textDocument", {}).get("uri", "")
        self._diagnostic_cache.pop(uri, None)

    def _handle_did_close(self, params: dict[str, Any]) -> None:
        """Handle textDocument/didClose."""
        uri = params.get("textDocument", {}).get("uri", "")
        self.documents.pop(uri, None)
        self._diagnostic_cache.pop(uri, None)

    def _handle_diagnostic(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Handle textDocument/diagnostic - return diagnostics for a document."""
        uri = params.get("textDocument", {}).get("uri", "")
        file_path = Path(uri.replace("file://", ""))

        if not file_path.exists():
            return []

        ext = file_path.suffix.lower()
        language = SUPPORTED_EXTENSIONS.get(ext)
        if not language:
            return []

        # Check exclusions
        file_str = str(file_path)
        if any(pat in file_str for pat in self.config.get("exclude_patterns", [])):
            return []

        # Get rules
        rules = self._get_rules(language)

        # 增量诊断缓存：key 为文档 URI，命中则直接返回缓存结果（内容 hash 校验）
        content_hash = _content_hash(file_path)
        cached = self._diagnostic_cache.get(uri)
        if cached is not None and cached[0] == content_hash:
            return cached[1]

        # Check file and convert to LSP diagnostics
        severity_filter = self.config.get("severity_filter", "warning")
        issues = _facade().check_file(file_path, rules, severity_filter)
        diagnostics = _issues_to_diagnostics(issues)

        self._diagnostic_cache[uri] = (content_hash, diagnostics)
        return diagnostics

    def _handle_code_action(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Handle textDocument/codeAction - return quick fixes."""
        return _code_action_impl(self, params)

    def _handle_code_lens(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Handle textDocument/codeLens - show issue summary."""
        return _code_lens_impl(self, params)

    def _handle_hover(self, params: dict[str, Any]) -> dict[str, Any] | None:
        """Handle textDocument/hover - show rule info on hover."""
        return _hover_impl(self, params)

    def _handle_config_change(self, params: dict[str, Any]) -> None:
        """Handle workspace/didChangeConfiguration."""
        settings = params.get("settings", {})
        if "adg" in settings:
            self.config.update(settings["adg"])

    def _handle_workspace_symbol(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Handle workspace/symbol - list all rules."""
        return _workspace_symbol_impl(self, params)

    def _get_rules(self, language: str) -> dict[str, Any]:
        """Get rules for a language, with caching."""
        if language not in self.rules_cache:
            self.rules_cache[language] = _facade().load_rules_for_language(language)
        return self.rules_cache[language]


AdgLanguageServer.__module__ = "tools.lsp.server"
