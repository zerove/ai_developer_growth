"""参数解析器构建（自 cli.py 拆分，build_parser 整函数逐字保全）。"""

from __future__ import annotations

import argparse
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Language-specific code quality validator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s src/ --lang python
  %(prog)s lib/ --lang typescript --format json -o report.json
  %(prog)s . --auto-detect --format html -o report.html
  %(prog)s main.rs --lang rust --fix --dry-run
  %(prog)s . --auto-detect --max-errors 0 --max-warnings 10
  %(prog)s . --auto-detect --linters ruff mypy
  %(prog)s . --auto-detect --health-score
  %(prog)s . --auto-detect --custom-rules .ai-rules/
        """,
    )
    parser.add_argument("path", type=Path, help="File or directory to validate")
    parser.add_argument(
        "--lang",
        choices=[
            "python",
            "typescript",
            "rust",
            "go",
            "java",
            "kotlin",
            "csharp",
            "php",
            "ruby",
            "cpp",
            "swift",
            "scala",
            "elixir",
            "lua",
            "javascript",
            "zig",
            "r",
            "clojure",
            "haskell",
            "dart",
            "powershell",
            "perl",
            "assembly",
            "fortran",
            "matlab",
            "graphql",
        ],
        help="Language to validate against",
    )
    parser.add_argument(
        "--auto-detect",
        action="store_true",
        help="Auto-detect language from file extensions",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output results as JSON (legacy)",
    )
    parser.add_argument("--fail-on-warnings", action="store_true", help="Exit with error on warnings")
    parser.add_argument(
        "--exclude",
        nargs="*",
        default=["node_modules", "target", "vendor", ".git", "__pycache__", ".venv"],
        help="Directories to exclude",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "html", "junit", "sarif"],
        default="text",
        help="Output format (default: text). sarif = GitHub Code Scanning",
    )
    parser.add_argument("-o", "--output", type=Path, help="Write report to file")
    parser.add_argument(
        "--max-errors",
        type=int,
        default=None,
        help="Max allowed errors (exit 1 if exceeded)",
    )
    parser.add_argument(
        "--max-warnings",
        type=int,
        default=None,
        help="Max allowed warnings (exit 1 if exceeded)",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Apply auto-fixes (writes to disk; combine with --dry-run to preview)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what --fix would change without writing",
    )
    parser.add_argument(
        "--custom-rules",
        type=Path,
        help=(
            "Project dir containing .ai-rules/*.yml "
            "(note: point at the dir that *contains* .ai-rules, not at .ai-rules itself)"
        ),
    )
    parser.add_argument("--health-score", action="store_true", help="Show project health score")
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Skip files unchanged since last check (uses .rule-cache)",
    )
    parser.add_argument(
        "--changed-files",
        nargs="*",
        type=Path,
        help="Only check these specific files (for incremental)",
    )
    parser.add_argument(
        "--linters",
        nargs="*",
        choices=["ruff", "mypy", "eslint", "golangci-lint"],
        help="Run external linters and aggregate results",
    )
    return parser
