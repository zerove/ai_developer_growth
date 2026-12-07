"""secret_scanner 的纯辅助函数。"""

from __future__ import annotations

from pathlib import Path


def _count_scanned_files(path: Path, scan_workspace: bool) -> int:
    """统计扫描文件数 (模块级 helper, Phase 33b-6 fix, ADR-047).

    仅在 scan_workspace=True 时统计 (其他模式 git-history/pr-diff 涉及 git 状态).
    path 是文件 → 1. path 是目录 → glob 计数 (排除 .git/子目录).
    """
    if not scan_workspace:
        return 0
    if path.is_file():
        return 1
    if path.is_dir():
        return sum(1 for p in path.rglob("*") if p.is_file() and ".git" not in p.parts)
    return 0
