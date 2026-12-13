"""basic_checks 基础命令域（ADR-130 拆分真源）。函数体逐字迁移。

_run_subprocess 经门面 subprocess 属性执行（patch 面：basic_checks.subprocess.run）；
run_* 经门面 _run_subprocess 解析（patch 面）。
"""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

from tools.scripts._common import ruff_command as ruff_command  # noqa: PLC0414 供解析器回退
from tools.scripts.hooks._basic_checks_resolver import _resolve_attr

if TYPE_CHECKING:
    CheckResult = tuple[bool, str]

# Supported code file extensions for file-based checks
CODE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".rs",
        ".go",
        ".java",
        ".kt",
        ".cs",
        ".php",
        ".rb",
        ".cpp",
        ".swift",
        ".scala",
        ".ex",
        ".exs",
        ".lua",
        ".zig",
        ".r",
        ".R",
        ".clj",
        ".hs",
        ".dart",
        ".ps1",
    }
)

# Subset used for incremental/diff checks (languages with active rule support)
INCREMENTAL_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".rs",
        ".go",
        ".java",
        ".kt",
        ".cs",
        ".php",
        ".rb",
        ".cpp",
        ".swift",
        ".scala",
        ".dart",
    }
)


def _run_subprocess(
    cmd: list[str],
    *,
    timeout: int = 120,
    description: str = "",
) -> tuple[bool, str]:
    """Run a subprocess command and return (passed, output).

    Args:
        cmd: Command and arguments to execute.
        timeout: Timeout in seconds.
        description: Human-readable name for error messages.
    """
    try:
        result = _resolve_attr("subprocess").run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return result.returncode == 0, result.stdout + result.stderr
    except FileNotFoundError:
        return False, f"{description}: command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return False, f"{description}: timed out after {timeout}s"


def run_lint(fix: bool = False) -> tuple[bool, str]:
    """Run ruff lint check;fix=True 时原地改写。"""
    cmd = _resolve_attr("ruff_command")("check", "--fix", ".") if fix else _resolve_attr("ruff_command")("check", ".")
    return _resolve_attr("_run_subprocess")(cmd, timeout=120, description="Lint")


def run_format_check(fix: bool = False) -> tuple[bool, str]:
    """Run ruff format check;fix=True 时原地改写 (不是校验, 是应用)。"""
    cmd = _resolve_attr("ruff_command")("format", "." if fix else "--check", ".")
    return _resolve_attr("_run_subprocess")(cmd, timeout=120, description="Format")


def run_typecheck() -> tuple[bool, str]:
    """Run mypy type check（与 CI/pyproject 口径对齐）。"""
    return _resolve_attr("_run_subprocess")(
        [_resolve_attr("sys").executable, "-m", "mypy", "tools", ".jcode", "ai-dev-framework/src"],
        timeout=180,
        description="Type check",
    )
