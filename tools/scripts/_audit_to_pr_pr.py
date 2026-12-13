"""audit_to_pr PR 创建域真源（ADR-138）：git/gh 前置检查与 PR 创建。"""

from __future__ import annotations

import os
import subprocess
from contextlib import suppress
from typing import Any

from tools.scripts._audit_to_pr_resolver import _resolve_attr


def _check_git_repo() -> dict[str, Any] | None:
    """检查是否在 git 仓库中。返回 None 表示通过，否则返回错误字典。"""
    try:
        _resolve_attr("subprocess").run(
            ["git", "rev-parse", "--git-dir"],
            check=True,
            capture_output=True,
            timeout=300,
        )
    except _resolve_attr("subprocess").CalledProcessError:
        return {"success": False, "error": "Not a git repository"}
    return None


def _check_gh_cli() -> dict[str, Any] | None:
    """检查 gh CLI 是否可用。返回 None 表示通过，否则返回错误字典。"""
    try:
        _resolve_attr("subprocess").run(["gh", "--version"], check=True, capture_output=True, timeout=10)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {
            "success": False,
            "error": "GitHub CLI (gh) not found or not authenticated",
        }
    return None


def _get_current_branch() -> str:
    """获取当前分支名称。"""
    result = _resolve_attr("subprocess").run(
        ["git", "branch", "--show-current"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    return result.stdout.strip()


def _create_temp_branch() -> str:
    """创建临时分支并返回分支名。"""
    import uuid

    head_branch = f"audit-report-{uuid.uuid4().hex[:8]}"
    _resolve_attr("subprocess").run(["git", "checkout", "-b", head_branch], check=True, capture_output=True, timeout=10)
    return head_branch


def _push_branch(head_branch: str) -> None:
    """推送分支到远程。"""
    _resolve_attr("subprocess").run(
        ["git", "push", "-u", "origin", head_branch], check=True, capture_output=True, timeout=60
    )


def _create_pr_with_body(title: str, body_file: str, base_branch: str, head_branch: str) -> dict[str, Any]:
    """使用 body 文件创建 PR。"""
    cmd = [
        "gh",
        "pr",
        "create",
        "--title",
        title,
        "--body-file",
        body_file,
        "--base",
        base_branch,
        "--head",
        head_branch,
    ]
    result = _resolve_attr("subprocess").run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode == 0:
        return {"success": True, "pr_url": result.stdout.strip()}
    error = result.stderr.strip()
    if "not permitted to create or approve pull requests" in error:
        error = (
            "GitHub Actions 无权创建 PR (createPullRequest 被禁止). "
            "修复: 1) 在仓库 Settings → Actions → General → Workflow permissions 勾选 "
            "'Allow GitHub Actions to create and approve pull requests'; "
            "2) 或在仓库配置 GH_PAT secret (需 repo 权限的 PAT), 并在 workflow 中传入."
        )
    return {"success": False, "error": error}


def _write_body_to_tempfile(body: str) -> str:
    """将 PR body 写入临时文件, 返回文件路径.

    V2.19 P3-36 拆分: 从 create_github_pr (B=6) 抽出.
    """
    import tempfile

    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        f.write(body)
        return f.name


def _resolve_head_branch() -> str:
    """解析要推送的分支: 当前分支 (非 main/master) 或新建临时分支.

    V2.19 P3-36 拆分: 从 create_github_pr (B=6) 抽出.
    """
    head_branch = _resolve_attr("_get_current_branch")()
    if head_branch in ["main", "master"]:
        head_branch = _resolve_attr("_create_temp_branch")()
    return head_branch


def create_github_pr(title: str, body: str, base_branch: str = "main") -> dict[str, Any]:
    """使用 GitHub CLI 创建 PR (orchestrator).

    V2.19 P3-36 拆分: 从 B=6 / 36 行函数拆出 2 个 helper.
    主函数仅负责: 前置检查 → 委托 2 helper + 推送 + 创建 → 清理.
    """
    if error := _resolve_attr("_check_git_repo")():
        return error
    if error := _resolve_attr("_check_gh_cli")():
        return error

    body_file = _resolve_attr("_write_body_to_tempfile")(body)
    try:
        head_branch = _resolve_attr("_resolve_head_branch")()
        _resolve_attr("_push_branch")(head_branch)
        return _resolve_attr("_create_pr_with_body")(title, body_file, base_branch, head_branch)
    except _resolve_attr("subprocess").CalledProcessError as e:
        return {"success": False, "error": str(e)}
    finally:
        with suppress(Exception):  # noqa: BLE001 - ignore cleanup failures
            os.unlink(body_file)
