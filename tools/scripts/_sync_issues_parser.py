"""sync_issues 的 CLI 参数解析辅助。"""

from __future__ import annotations

import argparse


def _build_sync_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器。"""
    parser = argparse.ArgumentParser(description="GitHub Projects/Issue 双向同步工具")
    parser.add_argument("--repo", required=True, help="仓库 (格式: owner/repo)")
    parser.add_argument("--project", type=int, required=True, help="Project 编号")
    parser.add_argument("--token", help="GitHub Token (默认读取 GITHUB_TOKEN 环境变量)")

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # full-sync
    sync_parser = subparsers.add_parser("full-sync", help="全量双向同步")
    sync_parser.add_argument("--dry-run", action="store_true", help="试运行")

    # sync-issue
    issue_parser = subparsers.add_parser("sync-issue", help="同步指定 Issue")
    issue_parser.add_argument("--issue", type=int, required=True, help="Issue 编号")

    # sync-project
    subparsers.add_parser("sync-project", help="从 Project 同步回 Issue")

    # list-project
    subparsers.add_parser("list-project", help="列出 Project 中的 Issue")

    # project-info
    subparsers.add_parser("project-info", help="显示 Project 信息")

    # sync-specific
    specific_parser = subparsers.add_parser("sync-issues", help="同步指定 Issue 列表")
    specific_parser.add_argument("--issues", nargs="+", type=int, required=True, help="Issue 编号列表")

    return parser
