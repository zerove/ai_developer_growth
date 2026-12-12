#!/usr/bin/env python3
"""Incremental validation with git diff integration (#7).

Only validates files that have changed since last commit or a specified ref.

Usage:
    python -m tools.scripts.validate_language_rules --all --incremental
    python -m tools.scripts.validate_language_rules --all --git-diff HEAD~1
    python -m tools.scripts.validate_language_rules --all --git-diff main
    python -m tools.scripts.validate_language_rules --lang python --git-diff HEAD
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401


from tools.scripts._common import (  # noqa: E402
    filter_supported_files,
    handle_error,
)
from tools.scripts._common import (
    git_changed_files as _git_changed_files,
)
from tools.scripts._common import (
    git_staged_files as _git_staged_files,
)
from tools.scripts._common import (
    git_untracked_files as _git_untracked_files,
)


def get_git_changed_files(ref: str = "HEAD", repo_dir: str | None = None) -> list[Path]:
    """Get files changed since a git ref（ADR-093 委托 _common.git_changed_files）。

    保留本入口既有语义：主 ref 失败回退 HEAD、仅保留存在路径、
    repo_dir 给定时拼接为绝对路径。
    """
    cwd = Path(repo_dir) if repo_dir is not None else None
    files = _git_changed_files(ref, cwd=cwd, diff_filter=None, fallback_refs=("HEAD",) if ref != "HEAD" else ())
    return [p for p in files if p.exists()]


def get_git_untracked_files(repo_dir: str | None = None) -> list[Path]:
    """Get untracked files in the repository（ADR-093 委托 _common.git_untracked_files）。"""
    cwd = Path(repo_dir) if repo_dir is not None else None
    return _git_untracked_files(cwd=cwd, require_existing=True)


def get_git_staged_files(repo_dir: str | None = None) -> list[Path]:
    """Get staged (cached) files（ADR-093 委托 _common.git_staged_files）。"""
    cwd = Path(repo_dir) if repo_dir is not None else None
    files = _git_staged_files(cwd=cwd, diff_filter=None)
    return [p for p in files if p.exists()]


def get_incremental_files(
    repo_dir: str | None = None,
    ref: str | None = None,
) -> list[Path]:
    """Get files that need validation (changed + untracked + staged).

    If ref is provided, get files changed since that ref.
    Otherwise, get untracked + staged files (pre-commit mode).
    """
    files: set[Path] = set()

    if ref:
        # Post-commit mode: validate files changed since ref
        files.update(get_git_changed_files(ref, repo_dir))
    else:
        # Pre-commit mode: validate staged + untracked files
        files.update(get_git_staged_files(repo_dir))
        files.update(get_git_untracked_files(repo_dir))

    return sorted(files)


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Get files changed by git diff")
    parser.add_argument("--ref", type=str, default=None, help="Git ref to compare against")
    parser.add_argument("--repo-dir", type=str, default=None, help="Repository root")
    parser.add_argument(
        "--supported-only",
        action="store_true",
        help="Filter to supported languages only",
    )
    parser.add_argument("--json", action="store_true", dest="json_output", help="Output as JSON")
    parser.add_argument("--verbose", action="store_true", help="Detailed output")
    args = parser.parse_args()

    try:
        files = get_incremental_files(args.repo_dir, args.ref)

        if args.supported_only:
            files = filter_supported_files(files)

        if args.json_output:
            print(json.dumps([str(f) for f in files], indent=2))
        else:
            for f in files:
                print(f)

        if args.verbose:
            print(f"\n{len(files)} files changed", file=sys.stderr)
        return 0
    except Exception as e:  # noqa: BLE001 -- CLI 顶层边界，失败经 handle_error 转 exit 1
        handle_error(e, script="git_diff_incremental")
        return 1


if __name__ == "__main__":
    sys.exit(main())
