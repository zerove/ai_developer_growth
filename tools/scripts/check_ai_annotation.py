#!/usr/bin/env python3
"""
AI 代码标注检查器

检查代码中是否包含 AI 生成标注，确保 AI 编写的代码可追溯。
符合 GOVERNANCE.md 关于 AI 代码标注的要求。

用法:
    python -m tools.scripts.check_ai_annotation [--strict] [--path PATH]

标注格式:
    # ai-generated: <model> <date> <purpose>
    # ai-assisted: <model> <date> <purpose>
    # ai-reviewed: <model> <date>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ._check_ai_annotation_constants import (
    _AI_GENERATED_INDICATORS as _AI_GENERATED_INDICATORS,
)
from ._check_ai_annotation_constants import (
    _DEFAULT_SCAN_ROOT as _DEFAULT_SCAN_ROOT,
)
from ._check_ai_annotation_constants import (
    _FORWARD_WINDOW as _FORWARD_WINDOW,
)
from ._check_ai_annotation_constants import (
    _FUNCTION_DEF_RE as _FUNCTION_DEF_RE,
)
from ._check_ai_annotation_constants import (
    _STRICT_CORE_PREFIX as _STRICT_CORE_PREFIX,
)
from ._check_ai_annotation_constants import (
    _STRICT_MIN_CONTENT_LEN as _STRICT_MIN_CONTENT_LEN,
)
from ._check_ai_annotation_constants import (
    _STRICT_SCAN_HEADER_LINES as _STRICT_SCAN_HEADER_LINES,
)
from ._check_ai_annotation_constants import (
    AI_ASSISTED_PATTERN as AI_ASSISTED_PATTERN,
)
from ._check_ai_annotation_constants import (
    AI_GEN_PATTERN as AI_GEN_PATTERN,
)
from ._check_ai_annotation_constants import (
    AI_GENERATED_PATTERN as AI_GENERATED_PATTERN,
)
from ._check_ai_annotation_constants import (
    AI_REVIEWED_PATTERN as AI_REVIEWED_PATTERN,
)
from ._check_ai_annotation_constants import (
    TARGET_EXTENSIONS as TARGET_EXTENSIONS,
)
from ._check_ai_annotation_output import (
    _build_missing_annotation_issue as _build_missing_annotation_issue,
)
from ._check_ai_annotation_output import (
    _content_has_ai_marker as _content_has_ai_marker,
)
from ._check_ai_annotation_output import (
    _decide_status as _decide_status,
)
from ._check_ai_annotation_output import (
    _has_strict_annotation as _has_strict_annotation,
)
from ._check_ai_annotation_output import (
    _print_issues as _print_issues,
)
from ._check_ai_annotation_output import (
    _print_summary as _print_summary,
)
from ._check_ai_annotation_output import (
    _read_file_or_error as _read_file_or_error,
)
from ._check_ai_annotation_scan import _scan_path as _scan_path


def has_ai_annotation(content: str) -> bool:
    """检查内容是否包含 AI 标注 (兼容旧测试: # [AI-GEN])"""
    return bool(AI_GEN_PATTERN.search(content))


def _line_has_ai_indicator(line: str) -> bool:
    """单行是否匹配任一 AI 生成指标 regex.

    V2.19 P3-17 拆分: 从 detect_ai_generated_functions (B=9) 抽出.
    """
    return any(p.search(line) for p in _AI_GENERATED_INDICATORS)


def _collect_functions_in_window(
    lines: list[str],
    start: int,
    reported_lines: set[int],
) -> list[dict[str, Any]]:
    """在注释行后续 _FORWARD_WINDOW 行内收集函数定义.

    V2.19 P3-17 拆分: 从 detect_ai_generated_functions (B=9) 抽出.
    """
    results: list[dict[str, Any]] = []
    upper = min(start + _FORWARD_WINDOW, len(lines))
    for j in range(start, upper):
        func_match = _FUNCTION_DEF_RE.match(lines[j])
        if func_match is None:
            continue
        line_no = j + 1
        if line_no in reported_lines:
            continue
        reported_lines.add(line_no)
        results.append({"function": func_match.group(1), "line": line_no})
    return results


def detect_ai_generated_functions(content: str) -> list[dict[str, Any]]:
    """检测可能由 AI 生成的函数 (orchestrator).

    V2.19 P3-17 拆分: 从 B=9 / 25 行函数拆出 2 个 helper + 提升常量.
    主函数仅负责: 遍历注释行 → 委托判定 + 窗口收集 → 去重.
    """
    lines = content.split("\n")
    reported: set[int] = set()
    results: list[dict[str, Any]] = []

    for i, line in enumerate(lines):
        # 仅检测注释行中的 AI 指标，避免命中字符串字面量
        if not line.lstrip().startswith("#"):
            continue
        if not _line_has_ai_indicator(line):
            continue
        results.extend(_collect_functions_in_window(lines, i + 1, reported))

    return results


def check_file(filepath: Path) -> dict[str, Any]:
    """检查单个文件的 AI 标注 (orchestrator).

    V2.19 P3-21 拆分: 从 B=7 / 33 行函数拆出 2 个 helper.
    主函数仅负责: 读文件 → 判定 has_marker/has_annotation → 构造 result.
    """
    content_or_error = _read_file_or_error(filepath)
    if isinstance(content_or_error, dict):
        return content_or_error
    content = content_or_error

    has_annotation = has_ai_annotation(content)
    has_marker = _content_has_ai_marker(content)

    if has_marker and not has_annotation:
        return {
            "passed": False,
            "issues": ["检测到 AI 生成标记但缺少标准 # [AI-GEN] 标注"],
            "has_annotation": False,
        }
    return {"passed": True, "issues": [], "has_annotation": has_annotation}


def fix_file(filepath: Path, model: str = "AI") -> bool:
    """尝试自动修复文件添加标注 (兼容旧测试)"""
    try:
        content = filepath.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False

    if has_ai_annotation(content):
        return False  # 已有标注

    # 添加标注到文件开头
    new_content = f"# [AI-GEN] Generated by {model}\n{content}"
    try:
        filepath.write_text(new_content, encoding="utf-8")
        return True
    except (OSError, UnicodeEncodeError):
        return False


def check_strict_mode(filepath: Path) -> list[dict[str, Any]]:
    """严格模式：检查所有非空 Python 文件是否有 AI 标注（可选策略）.

    V2.19 P3-18 拆分: 从 B=9 / 32 行函数拆出 2 个 helper.
    主函数仅负责: 读取文件 → 路径守卫 → 委托扫描 → 条件追加 issue.
    """
    try:
        content = filepath.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []

    # 只检查项目核心代码（tools/scripts/ 下的文件）
    if _STRICT_CORE_PREFIX not in str(filepath):
        return []

    if _has_strict_annotation(content.split("\n")):
        return []

    # 对于核心脚本，建议有标注（但不强制，仅警告）
    if len(content.strip()) <= _STRICT_MIN_CONTENT_LEN:
        return []
    return [_build_missing_annotation_issue(filepath)]


def _scan_default_root() -> list[Path]:
    """默认扫描 tools/scripts 下所有 .py (排除 __pycache__).

    V2.19 P3-20 拆分: 从 _collect_files (B=8) 抽出.
    """
    return [f for f in Path(_DEFAULT_SCAN_ROOT).rglob("*.py") if "__pycache__" not in str(f)]


def _collect_files(args: argparse.Namespace) -> list[Path]:
    """根据 args 收集待检查文件 (orchestrator).

    V2.19 P3-20 拆分: 从 B=8 / 7 行函数拆出 2 个 helper.
    3 路策略: --file (单文件) / --path (目录递归) / 默认 (tools/scripts 全部 .py).
    """
    if args.file:
        return [args.file]
    if args.path:
        return _scan_path(args.path)
    return _scan_default_root()


def _try_apply_fix(filepath: Path, args: argparse.Namespace, has_annotation: bool) -> int:
    """尝试自动修复, 打印提示, 返回是否修复 (0/1).

    V2.19 P3-19 拆分: 从 _process_file (B=9) 抽出.
    """
    if not args.fix or has_annotation:
        return 0
    if not fix_file(filepath, args.model):
        return 0
    print(f"   🔧 {filepath.name} - 已自动标注")
    return 1


def _process_file(filepath: Path, args: argparse.Namespace) -> tuple[str, int]:
    """处理单文件, 返回 (status, fix_applied) (orchestrator).

    V2.19 P3-49 拆分: 从 B=6 / 19 行函数拆出 _decide_status.
    主函数仅负责: check_file → 委托 print+fix+decide → 汇总.
    """
    result = check_file(filepath)
    passed = result["passed"]
    has_annotation = result["has_annotation"]

    if not passed:
        _print_issues(result)
    fix_applied = _try_apply_fix(filepath, args, has_annotation)
    return _decide_status(passed, has_annotation, args.strict, fix_applied)


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="检查 AI 代码标注")
    parser.add_argument("--path", type=Path, help="检查指定目录")
    parser.add_argument("--file", type=Path, help="检查单个文件")
    parser.add_argument("--fix", action="store_true", help="自动添加标注")
    parser.add_argument("--model", default="unknown", help="AI 模型名称")
    parser.add_argument("--strict", action="store_true", help="严格模式 (警告未标注)")
    args = parser.parse_args()

    print("=" * 60)
    print("  AI 代码标注检查")
    print("=" * 60)

    files_to_check = _collect_files(args)

    passed = 0
    warned = 0
    failed = 0

    for filepath in sorted(files_to_check):
        status, _ = _process_file(filepath, args)
        if status == "pass":
            print(f"✅ {filepath.name}")
            passed += 1
        elif status == "warn":
            print(f"⚠️  {filepath.name} - 缺少 [AI-GEN] 标注")
            warned += 1
        else:
            print(f"❌ {filepath.name}")
            failed += 1

    _print_summary(passed, warned, failed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
