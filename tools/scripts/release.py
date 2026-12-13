#!/usr/bin/env python3
"""
JCode Platform - Release Automation Script

功能:
- 语义化版本管理 (SemVer)
- 自动 CHANGELOG 生成
- 版本标记与 Git 标签
- 发布说明生成
- 集成: Docker 构建、SBOM、Cosign 签名 (后续脚本)

用法:
    python -m tools.scripts.release --version v2.0.0 --changelog
    python -m tools.scripts.release --bump patch --dry-run
    python -m tools.scripts.release --version v2.0.0 --push
"""

from __future__ import annotations

import sys

from tools.scripts._release_cli import cmd_bump as cmd_bump
from tools.scripts._release_cli import cmd_changelog as cmd_changelog
from tools.scripts._release_cli import cmd_verify as cmd_verify
from tools.scripts._release_cli import cmd_version as cmd_version
from tools.scripts._release_cli import main as main
from tools.scripts._release_core import CHANGELOG_PATH as CHANGELOG_PATH
from tools.scripts._release_core import COMMIT_TYPES as COMMIT_TYPES
from tools.scripts._release_core import PYPROJECT_PATH as PYPROJECT_PATH
from tools.scripts._release_core import REPO_ROOT as REPO_ROOT
from tools.scripts._release_core import VERSION_FILE as VERSION_FILE
from tools.scripts._release_core import VERSION_TYPES as VERSION_TYPES
from tools.scripts._release_core import bump_version as bump_version
from tools.scripts._release_core import create_git_tag as create_git_tag
from tools.scripts._release_core import generate_changelog_entry as generate_changelog_entry
from tools.scripts._release_core import get_current_version as get_current_version
from tools.scripts._release_core import get_git_log as get_git_log
from tools.scripts._release_core import get_last_tag as get_last_tag
from tools.scripts._release_core import group_commits_by_type as group_commits_by_type
from tools.scripts._release_core import parse_conventional_commit as parse_conventional_commit
from tools.scripts._release_core import push_git_tag as push_git_tag
from tools.scripts._release_core import run_cmd as run_cmd
from tools.scripts._release_core import update_changelog as update_changelog
from tools.scripts._release_core import update_version_files as update_version_files
from tools.scripts._release_semver import parse_version as parse_version

__all__ = [
    "CHANGELOG_PATH",
    "COMMIT_TYPES",
    "PYPROJECT_PATH",
    "REPO_ROOT",
    "VERSION_FILE",
    "VERSION_TYPES",
    "bump_version",
    "cmd_bump",
    "cmd_changelog",
    "cmd_verify",
    "cmd_version",
    "create_git_tag",
    "generate_changelog_entry",
    "get_current_version",
    "get_git_log",
    "get_last_tag",
    "group_commits_by_type",
    "main",
    "parse_conventional_commit",
    "parse_version",
    "push_git_tag",
    "run_cmd",
    "update_changelog",
    "update_version_files",
]


if __name__ == "__main__":
    sys.exit(main())
