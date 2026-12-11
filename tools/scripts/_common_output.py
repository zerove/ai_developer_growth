"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from tools.scripts._common_languages import SUPPORTED_EXTENSIONS

#: 失败输出最多打印的行数；超长输出按「头 + 尾」截断。
_MAX_FAILURE_LINES = 40
#: 截断时保留的头部行数（通常是命令/环境信息）。
_FAILURE_HEAD_LINES = 10


def print_check(name: str, passed: bool, output: str = "") -> None:
    """输出检查结果，使用中文格式。

    失败输出按「头 10 行 + 尾 30 行」截断, 而不是只取前 20 行:
    pytest/mypy 这类工具的关键信息(**失败用例名、汇总行、崩溃栈**)都在末尾,
    只截头部会把真正原因整段丢掉 —— 在 CI 日志里表现为"只看到测试开始,
    看不到为什么失败", 排查时只能盲猜。
    """
    label = "通过" if passed else "失败"
    icon = "✅" if passed else "❌"
    print(f"{icon} [{label}] {name}")
    if not output or passed:
        return
    lines = output.strip().split("\n")
    if len(lines) <= _MAX_FAILURE_LINES:
        for line in lines:
            print(f"  {line}")
        return
    tail_lines = _MAX_FAILURE_LINES - _FAILURE_HEAD_LINES
    omitted = len(lines) - _FAILURE_HEAD_LINES - tail_lines
    for line in lines[:_FAILURE_HEAD_LINES]:
        print(f"  {line}")
    print(f"  ... 省略 {omitted} 行（共 {len(lines)} 行），末尾关键信息如下 ...")
    for line in lines[-tail_lines:]:
        print(f"  {line}")


def print_section(title: str) -> None:
    """打印中文分隔线和标题。"""
    line = "—" * 40
    print(f"\n{line}")
    print(f"  {title}")
    print(line)


def filter_supported_files(files: list[Path]) -> list[Path]:
    """Filter to only files supported by the rules engine."""
    return [f for f in files if f.suffix.lower() in SUPPORTED_EXTENSIONS]


def walk_files(root: Path, *, skip_dir: Callable[[str], bool] | None = None) -> list[Path]:
    """递归枚举 root 下的文件，并在遍历时就地剪枝跳过目录。

    Path.rglob 无法剪枝：进入 .venv/.git/node_modules 后才逐条过滤，仓库根
    实测会多枚举两万余条路径。os.walk 的 dirnames 原地切片可在进入前剪掉，
    这是 adg_cli / rules_engine / ai_quality_gate 三处文件发现的唯一实现。

    Args:
        root: 扫描根目录
        skip_dir: 目录名判定函数，返回 True 则不进入该目录

    Returns:
        文件路径列表（不含目录），顺序与 os.walk 一致，未排序。
    """
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        if skip_dir is not None:
            dirnames[:] = [name for name in dirnames if not skip_dir(name)]
        dirpath_obj = Path(dirpath)
        files.extend(dirpath_obj / name for name in filenames)
    return files
