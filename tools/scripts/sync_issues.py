#!/usr/bin/env python3
"""
GitHub Projects/Issue 双向同步工具

功能:
- 从 GitHub Projects 同步 Issue 到本地/远程
- 将本地变更推送到 GitHub Projects
- 支持自定义字段映射、标签同步、状态同步
- 支持增量同步、全量同步、冲突解决

用法:
    python sync_issues.py --sync-project PROJECT_NUMBER --repo OWNER/REPO
    python sync_issues.py --sync-issue ISSUE_NUMBER --repo OWNER/REPO
    python sync_issues.py --full-sync --repo OWNER/REPO --project PROJECT_NUMBER
"""

from __future__ import annotations

import argparse as argparse
import os as os
import sys
from dataclasses import dataclass
from typing import Any as Any
from typing import Protocol

import requests as requests
from github import Github as Github
from github.Issue import Issue as Issue
from github.Label import Label as Label
from github.Milestone import Milestone as Milestone

from tools.scripts._sync_issues_bulk import _SyncIssuesBulkMixin
from tools.scripts._sync_issues_cli import _execute_sync_command as _execute_sync_command
from tools.scripts._sync_issues_cli import _run_with_sync as _run_with_sync
from tools.scripts._sync_issues_cli import create_sync_tool as create_sync_tool
from tools.scripts._sync_issues_cli import main as main
from tools.scripts._sync_issues_core import _SyncIssuesCoreMixin
from tools.scripts._sync_issues_dispatch import _dispatch_sync_command as _dispatch_sync_command
from tools.scripts._sync_issues_from_project import _SyncIssuesFromProjectMixin
from tools.scripts._sync_issues_io import _print_json_result as _print_json_result
from tools.scripts._sync_issues_io import _resolve_token as _resolve_token
from tools.scripts._sync_issues_parser import _build_sync_parser as _build_sync_parser
from tools.scripts._sync_issues_project import _SyncIssuesProjectMixin


class ProjectCard(Protocol):
    """Project 卡片最小接口 (PyGithub ColumnCard 动态属性)。"""

    id: int
    column_id: str
    content_url: str | None
    note: str | None


@dataclass
class _SimpleCard:
    """ProjectCard 协议的轻量实现。"""

    id: int
    column_id: str
    content_url: str | None = None
    note: str | None = None


class GitHubProjectsSync(
    _SyncIssuesCoreMixin, _SyncIssuesProjectMixin, _SyncIssuesFromProjectMixin, _SyncIssuesBulkMixin
):
    """GitHub Projects/Issue 同步器"""


ProjectCard.__module__ = __name__
_SimpleCard.__module__ = __name__
GitHubProjectsSync.__module__ = __name__
create_sync_tool.__module__ = __name__
_execute_sync_command.__module__ = __name__
_run_with_sync.__module__ = __name__
main.__module__ = __name__

__all__ = [
    "GitHubProjectsSync",
    "ProjectCard",
    "_SimpleCard",
    "_build_sync_parser",
    "_dispatch_sync_command",
    "_execute_sync_command",
    "_print_json_result",
    "_resolve_token",
    "_run_with_sync",
    "create_sync_tool",
    "main",
]

if __name__ == "__main__":
    sys.exit(main())
