"""adg_cli 的 git 变更文件获取（ADR-093 委托 _common 真源）。

公开名与签名保留供 adg_cli/__init__ 再导出与 check.py 调用；
过滤集由 ACM 升为真源默认 ACMR（重命名新路径不再漏检），
结果按 cwd 拼接（子目录调用不再指错路径），仅保留存在路径。
"""

from __future__ import annotations

from pathlib import Path

from tools.scripts._common import (
    git_changed_files as _git_changed_files,
)
from tools.scripts._common import (
    git_staged_files as _git_staged_files,
)
from tools.scripts._common import (
    git_unstaged_files as _git_unstaged_files,
)


def _get_git_changed_files(since: str, cwd: Path | None = None) -> list[Path]:
    """Get list of files changed since a git reference."""
    files = _git_changed_files(since, cwd=cwd, require_existing=True)
    return [p for p in files if p.is_file()]


def _get_unstaged_files(cwd: Path | None = None) -> list[Path]:
    """Get list of unstaged changed files."""
    files = _git_unstaged_files(cwd=cwd, require_existing=True)
    return [p for p in files if p.is_file()]


def _get_staged_files(cwd: Path | None = None) -> list[Path]:
    """Get list of staged files."""
    files = _git_staged_files(cwd=cwd, require_existing=True)
    return [p for p in files if p.is_file()]
