"""sync_issues 的子命令分发辅助。"""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tools.scripts.sync_issues import GitHubProjectsSync


def _dispatch_sync_command(
    sync: GitHubProjectsSync,
    args: argparse.Namespace,
) -> object:
    """根据 args.command 分发到对应 sync 方法, 返结果对象 (无匹配返 None).

    V2.19 P3-48 拆分: 从 _execute_sync_command (B=7) 抽出.
    V2.22 P6-1 字典化: 用 dict 替代 if/elif 链.
    """
    command_handlers: dict[str, Any] = {
        "full-sync": lambda: sync.full_sync(dry_run=args.dry_run),
        "sync-issue": lambda: sync.sync_issue_to_project(args.issue),
        "sync-project": lambda: sync.sync_project_to_issues(),
        "list-project": lambda: sync.list_project_issues(),
        "project-info": lambda: sync.get_project_info(),
        "sync-issues": lambda: sync.sync_specific_issues(args.issues),
    }
    handler = command_handlers.get(args.command)
    return handler() if handler is not None else None
