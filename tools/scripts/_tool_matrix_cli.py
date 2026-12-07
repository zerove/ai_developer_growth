"""update_ai_tool_matrix 的 CLI 辅助。"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.scripts.update_ai_tool_matrix import ToolMatrixUpdater


async def _parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="AI Tool Matrix Updater")
    parser.add_argument("--check", action="store_true", help="Check for updates only")
    parser.add_argument("--update", action="store_true", help="Apply updates to matrix")
    parser.add_argument("--report", action="store_true", help="Generate update report")
    parser.add_argument("--output", type=str, help="Output file for report")

    args = parser.parse_args()

    if not any([args.check, args.update, args.report]):
        parser.print_help()
    return args


async def _run_checks(updater: ToolMatrixUpdater) -> None:
    """Run all update checks."""
    await updater.check_model_updates()
    updater._check_cli_versions()


async def _handle_update(updater: ToolMatrixUpdater) -> None:
    """Handle matrix update."""
    from tools.scripts.update_ai_tool_matrix import logger

    changed = updater.update_matrix()
    if changed:
        logger.info("Matrix updated successfully")
    else:
        logger.info("No changes needed")


async def _handle_report(updater: ToolMatrixUpdater, args: argparse.Namespace) -> None:
    """Generate and output report."""
    from tools.scripts.update_ai_tool_matrix import logger

    report = updater.generate_report()
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        logger.info(f"Report saved to {args.output}")
    else:
        print(report)
