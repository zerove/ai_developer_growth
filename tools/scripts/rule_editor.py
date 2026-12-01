#!/usr/bin/env python3
"""Multi-language Rule Editor (#10): online YAML editor with live regex preview.

Provides a web-based editor for creating and testing rules in real-time.

Usage:
    python -m tools.scripts.rule_editor
    python -m tools.scripts.rule_editor --port 8081
"""

from __future__ import annotations

import argparse
import sys

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401


from tools.scripts._rule_editor_html import HTML as HTML  # noqa: E402
from tools.scripts.rules_loader.web_base import RuleWebServer, run_server  # noqa: E402


class EditorHandler(RuleWebServer):
    page_title = "Rule Editor"

    def get_html_content(self) -> str:
        return HTML


def main() -> int:
    parser = argparse.ArgumentParser(description="Multi-language Rule Editor")
    parser.add_argument("--port", type=int, default=8081, help="Port")
    args = parser.parse_args()

    run_server(EditorHandler, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
