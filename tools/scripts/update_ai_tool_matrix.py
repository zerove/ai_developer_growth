#!/usr/bin/env python3
"""
AI Tool Matrix Auto-Update Script

Automates the process of checking for new model releases, tool versions,
and pricing updates to keep the AI Tool Matrix current.

Usage:
    python update_ai_tool_matrix.py --check          # Check for updates only
    python update_ai_tool_matrix.py --update         # Apply updates to markdown
    python update_ai_tool_matrix.py --generate-report # Generate update report
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._tool_matrix_checks import _ToolMatrixCheckMixin  # noqa: E402
from tools.scripts._tool_matrix_cli import _handle_report as _handle_report  # noqa: E402
from tools.scripts._tool_matrix_cli import _handle_update as _handle_update  # noqa: E402
from tools.scripts._tool_matrix_cli import _parse_args as _parse_args  # noqa: E402
from tools.scripts._tool_matrix_cli import _run_checks as _run_checks  # noqa: E402
from tools.scripts._tool_matrix_load import _ToolMatrixLoadMixin  # noqa: E402
from tools.scripts._tool_matrix_models import ModelInfo as ModelInfo  # noqa: E402
from tools.scripts._tool_matrix_parse import SourceType as SourceType  # noqa: E402
from tools.scripts._tool_matrix_parse import ToolInfo as ToolInfo  # noqa: E402
from tools.scripts._tool_matrix_report import _ToolMatrixReportMixin  # noqa: E402
from tools.scripts._tool_matrix_update import _ToolMatrixUpdateMixin  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

MATRIX_PATH = Path(__file__).parent.parent.parent / "docs" / "tools" / "ai-tool-matrix.md"
CONFIG_PATH = Path(__file__).parent / "tool_matrix_config.json"
CACHE_PATH = Path(__file__).parent / ".tool_matrix_cache.json"

__all__ = [
    "CACHE_PATH",
    "CONFIG_PATH",
    "MATRIX_PATH",
    "ModelInfo",
    "SourceType",
    "ToolInfo",
    "ToolMatrixUpdater",
    "logger",
    "main",
]


class ToolMatrixUpdater(
    _ToolMatrixLoadMixin,
    _ToolMatrixCheckMixin,
    _ToolMatrixUpdateMixin,
    _ToolMatrixReportMixin,
):
    def __init__(self) -> None:
        self.tools: dict[str, ToolInfo] = {}
        self.models: dict[str, ModelInfo] = {}
        self.matrix_content = ""
        self.config = self._load_config()
        self.cache = self._load_cache()


async def main() -> int:
    """Main entry point for AI Tool Matrix Updater."""
    args = await _parse_args()

    if not any([args.check, args.update, args.report]):
        return 0

    updater = ToolMatrixUpdater()
    updater.load_matrix()

    # Check versions
    await _run_checks(updater)

    if args.report or args.check:
        await _handle_report(updater, args)

    if args.update:
        await _handle_update(updater)

    return 0


if __name__ == "__main__":
    asyncio.run(main())
