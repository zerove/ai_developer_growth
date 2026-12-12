"""AI 代码质量门禁文件收集与过滤（ADR-105 拆分自 ai_quality_gate.py）。

函数逐字搬移自原 ai_quality_gate.py，行为不变。常量真源在 _ai_quality_gate_core。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.scripts._ai_quality_gate_helpers import _append_if_flag
from tools.scripts._common import walk_files

__all__ = [
    "_collect_files",
    "_collect_path_files",
    "_determine_checks",
    "_filter_excluded",
    "_parse_args",
]


def _parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="AI 代码质量门禁")
    parser.add_argument("--path", type=Path, help="检查指定目录")
    parser.add_argument("--file", type=Path, help="检查单个文件")
    parser.add_argument("--full", action="store_true", help="运行所有检查")
    parser.add_argument("--check-annotation", action="store_true", help="检查 AI 标注")
    parser.add_argument("--check-security", action="store_true", help="检查安全模式")
    parser.add_argument("--check-type", action="store_true", help="检查类型安全")
    parser.add_argument("--check-error", action="store_true", help="检查错误处理")
    parser.add_argument("--check-structure", action="store_true", help="检查代码结构")
    parser.add_argument("--check-patterns", action="store_true", help="检查所有反模式")
    parser.add_argument(
        "--check-language-rules",
        action="store_true",
        help="检查语言特定规则 (21种语言)",
    )
    parser.add_argument("--lang", help="指定语言 (配合 --check-language-rules)")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="输出格式")
    return parser.parse_args()


def _determine_checks(args: argparse.Namespace) -> list[str]:
    """Determine which checks to run based on args.

    V2.20 P4-51 拆分: 抽 _append_if_flag 收口 flag → checks append,
    主函数仅 full/else 分派 + 默认回退.
    """
    from tools.scripts import _ai_quality_gate_core as _core

    if args.full or args.check_patterns:
        return _core._ALL_CHECKS
    checks: list[str] = []
    _append_if_flag(checks, "annotation", args.check_annotation)
    _append_if_flag(checks, "security", args.check_security)
    _append_if_flag(checks, "type", args.check_type)
    _append_if_flag(checks, "error", args.check_error)
    _append_if_flag(checks, "structure", args.check_structure)
    _append_if_flag(checks, "language_rules", args.check_language_rules)
    return checks or _core._DEFAULT_CHECKS


def _collect_files(args: argparse.Namespace) -> list[Path]:
    """Collect files to check based on args.

    V2.20 P4-56 拆分: 抽 _collect_path_files 收口 args.path → rglob 扩展名遍历,
    模块级常量 _FILE_EXTENSIONS 收口 25 扩展名字面量,
    主函数仅 file/path/default 三路分派 + 过滤.
    """
    if args.file:
        files_to_check = [args.file]
    elif args.path:
        files_to_check = _collect_path_files(args.path)
    else:
        files_to_check = _collect_path_files(Path("tools/scripts"), {"py"})

    return _filter_excluded(files_to_check)


def _collect_path_files(path: Path, suffixes: set[str] | None = None) -> list[Path]:
    """从 path 递归收集支持扩展名的文件，遍历时剪枝缓存目录.

    Args:
        path: 搜索根目录
        suffixes: 覆盖默认后缀集合（不含点），默认使用 _SUPPORTED_SUFFIXES

    Returns:
        匹配文件列表
    """
    from tools.scripts import _ai_quality_gate_core as _core

    allowed = _core._SUPPORTED_SUFFIXES if suffixes is None else suffixes
    return [
        candidate
        for candidate in walk_files(path, skip_dir=lambda name: name in {"__pycache__", ".git"})
        if candidate.suffix in allowed
    ]


def _filter_excluded(files: list[Path]) -> list[Path]:
    """过滤 __pycache__/.git 目录 (模块级 helper).

    Args:
        files: 候选文件列表

    Returns:
        过滤后文件列表
    """
    return [f for f in files if "__pycache__" not in str(f) and ".git" not in str(f)]
