"""
ADG LSP Server - Language Server Protocol implementation for ADG Governance.

Provides IDE integration via the Language Server Protocol standard.
Any editor supporting LSP (Zed, VSCode, Neovim, Sublime, etc.) can use this.

Usage:
    python -m tools.lsp.server --stdio
    python -m tools.lsp.server --port 8080

Features:
    - Real-time diagnostics on file open/save/change
    - Quick fixes (code actions)
    - Code lenses showing issue summaries
    - Hover information for governance rules
    - SARIF import support
"""

from __future__ import annotations

import argparse
import logging
import sys  # noqa: F401 -- 测试经门面 sys 替换 stdio

# Import ADG core（补丁面符号须留在门面命名空间，子模块经门面解析）
from tools.lsp._lsp_helpers import _content_hash as _content_hash
from tools.lsp._lsp_server_class import (
    SUPPORTED_EXTENSIONS as SUPPORTED_EXTENSIONS,
)
from tools.lsp._lsp_server_class import (
    AdgLanguageServer as AdgLanguageServer,
)
from tools.lsp._lsp_transport import (
    _DOC_CHANGE_METHODS as _DOC_CHANGE_METHODS,
)
from tools.lsp._lsp_transport import (
    _publish_diagnostics as _publish_diagnostics,
)
from tools.lsp._lsp_transport import read_message as read_message
from tools.lsp._lsp_transport import run_stdio_server as run_stdio_server
from tools.lsp._lsp_transport import run_tcp_server as run_tcp_server
from tools.lsp._lsp_transport import send_notification as send_notification
from tools.lsp._lsp_transport import write_message as write_message
from tools.scripts.adg_cli import check_file as check_file
from tools.scripts.adg_cli import (
    load_project_config as load_project_config,
)
from tools.scripts.adg_cli import (
    load_rules_for_language as load_rules_for_language,
)

__all__ = [
    "SUPPORTED_EXTENSIONS",
    "AdgLanguageServer",
    "_DOC_CHANGE_METHODS",
    "_content_hash",
    "_publish_diagnostics",
    "check_file",
    "load_project_config",
    "load_rules_for_language",
    "logger",
    "main",
    "read_message",
    "run_stdio_server",
    "run_tcp_server",
    "send_notification",
    "write_message",
]

logger = logging.getLogger("adg-lsp")


def main() -> None:
    parser = argparse.ArgumentParser(description="ADG LSP Server")
    parser.add_argument("--stdio", action="store_true", help="Use stdio transport")
    parser.add_argument("--port", type=int, default=8080, help="TCP port (default: 8080)")
    parser.add_argument("--log-level", default="INFO", help="Log level")
    args = parser.parse_args()

    logging.basicConfig(level=getattr(logging, args.log_level.upper()))

    if args.stdio or not args.port:
        run_stdio_server()
    else:
        run_tcp_server(args.port)


if __name__ == "__main__":
    main()
