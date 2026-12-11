"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from tools.scripts._paths import get_project_root

#: run_command 默认超时 (秒)。此前默认 None 不设限, lint/审计类长任务
#: 可被单个外部命令无声挂死 (优化方案 P0); 需要更长时限的调用方
#: 显式传入 timeout 即可, 需要无限等候的显式传 None 例外并注明。
DEFAULT_COMMAND_TIMEOUT = 300


def run_command(
    cmd: list[str], cwd: Path | None = None, timeout: float | None = DEFAULT_COMMAND_TIMEOUT
) -> tuple[int, str]:
    """Run command and return (exit_code, combined_output).

    timeout 默认 300s (见 DEFAULT_COMMAND_TIMEOUT); 显式 None 表示
    不设限 (仅限确知会长跑的入口, 须调用方自行承担挂死风险)。
    """
    if cwd is None:
        cwd = get_project_root()
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"命令超时 ({timeout}s): {' '.join(cmd)}"
    return result.returncode, result.stdout + result.stderr


def _parse_git_name_lines(output: str, base: Path | None) -> list[Path]:
    """把 git --name-only 输出按行解析为 Path；base 给定时拼接为 base/相对路径。"""
    paths: list[Path] = []
    for raw in output.splitlines():
        line = raw.strip()
        if not line:
            continue
        paths.append(Path(line) if base is None else base / line)
    return paths


def _run_git_name_only(
    args: list[str],
    *,
    cwd: Path | None,
    timeout: float = 30,
) -> tuple[list[Path], bool]:
    """执行一条 git 文件名命令，返回 (路径列表, 是否成功)。

    成功但无输出时返回 ([], True)；非零退出/超时/无 git 时返回 ([], False)，
    供需要区分「失败」与「无变更」的调用方（如 basic_checks 三态契约）使用。
    """
    try:
        result = subprocess.run(args, capture_output=True, text=True, cwd=cwd, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return [], False
    if result.returncode != 0:
        return [], False
    return _parse_git_name_lines(result.stdout, cwd), True


def git_changed_files(
    ref: str = "HEAD",
    *,
    cwd: Path | None = None,
    diff_filter: str | None = "ACMR",
    timeout: float = 30,
    fallback_refs: tuple[str, ...] = (),
    require_existing: bool = False,
) -> list[Path]:
    """增量变更文件获取唯一实现（ADR-093）。

    语义：`git diff --name-only [--diff-filter=<diff_filter>] <ref>`；
    主 ref 失败时按 fallback_refs 顺序逐个重试，首个成功即停（不要求非空，
    「成功但为空」表示该 ref 下无变更，不再试下一 ref）；全部失败返回 []。
    diff_filter=None 表示不加过滤。cwd 给定时结果拼接为 cwd/相对路径。
    require_existing=True 时过滤不存在的路径（删除后文件不可校验）。
    """
    filter_args = [f"--diff-filter={diff_filter}"] if diff_filter else []
    files: list[Path] = []
    ok = False
    for candidate in (ref, *fallback_refs):
        files, ok = _run_git_name_only(
            ["git", "diff", "--name-only", *filter_args, candidate],
            cwd=cwd,
            timeout=timeout,
        )
        if ok:
            break
    if not ok:
        return []
    if require_existing:
        files = [p for p in files if p.exists()]
    return files


def git_staged_files(
    *,
    cwd: Path | None = None,
    diff_filter: str | None = "ACMR",
    timeout: float = 30,
    require_existing: bool = False,
) -> list[Path]:
    """已暂存文件（`git diff --cached --name-only`）。"""
    filter_args = [f"--diff-filter={diff_filter}"] if diff_filter else []
    files, ok = _run_git_name_only(
        ["git", "diff", "--cached", "--name-only", *filter_args],
        cwd=cwd,
        timeout=timeout,
    )
    if not ok:
        return []
    if require_existing:
        files = [p for p in files if p.exists()]
    return files


def git_unstaged_files(
    *,
    cwd: Path | None = None,
    diff_filter: str | None = "ACMR",
    timeout: float = 30,
    require_existing: bool = False,
) -> list[Path]:
    """未暂存变更文件（`git diff --name-only`）。"""
    filter_args = [f"--diff-filter={diff_filter}"] if diff_filter else []
    files, ok = _run_git_name_only(
        ["git", "diff", "--name-only", *filter_args],
        cwd=cwd,
        timeout=timeout,
    )
    if not ok:
        return []
    if require_existing:
        files = [p for p in files if p.exists()]
    return files


def git_untracked_files(
    *,
    cwd: Path | None = None,
    timeout: float = 30,
    require_existing: bool = False,
) -> list[Path]:
    """未跟踪文件（`git ls-files --others --exclude-standard`）。"""
    files, ok = _run_git_name_only(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=cwd,
        timeout=timeout,
    )
    if not ok:
        return []
    if require_existing:
        files = [p for p in files if p.exists()]
    return files
