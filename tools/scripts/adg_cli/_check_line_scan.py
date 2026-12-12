"""逐行与 Rust 扫描域真源（check.py 拆分）：逐行扫描与 Rust 文档/错误上下文判定。

由门面 check.py 再导出全部符号；``guard_pattern`` 调用点经门面解析
（ADR-103），以保住测试对门面 ``guard_pattern`` 属性的替换面。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts.adg_cli.core import Issue, _make_issue
from tools.scripts.rules_engine.regex_cache import guard_pattern as guard_pattern

if TYPE_CHECKING:
    pass


def _facade() -> Any:
    """解析门面模块（ADR-103 解析器模式）：经门面读取被替换属性。"""
    facade = sys.modules.get("tools.scripts.adg_cli.check")
    if facade is not None:
        return facade
    return sys.modules[__name__]


def _question_mark_has_error_context(line: str, column: int) -> bool:
    """Return whether `?` follows an error-context wrapper on the same line."""
    prefix = line[: max(column - 1, 0)].rstrip()
    return re.search(r"\.(?:context|with_context|map_err)\s*\(.*\)\s*$", prefix) is not None


def _enclosing_rust_fn_returns_option(lines: list[str], line_num: int) -> bool:
    """Return whether the nearest enclosing Rust `fn` returns `Option`.

    `Option::?` does not need `Result` error context. Keep `?` checks for
    functions returning `Result`, where error context can be useful.
    """
    k = line_num - 2
    while k >= 0:
        stripped = lines[k].strip()
        if re.search(r"\bfn\s+\w+", stripped):
            # Gather a multi-line signature until the body opens.
            signature = stripped
            j = k + 1
            while "{" not in signature and j < len(lines) and j < k + 12:
                signature += " " + lines[j].strip()
                j += 1

            current_line = lines[line_num - 1] if 0 < line_num <= len(lines) else ""
            question_pos = current_line.find("?")
            current_prefix = current_line[:question_pos] if question_pos >= 0 else current_line
            region = "\n".join(lines[k : line_num - 1] + [current_prefix])
            if re.search(r"\|\|\s*->\s*Result\b", region):
                return False

            return "-> Option<" in signature or "-> Option " in signature
        k -= 1
    return False


def _has_rust_doc_comment_before(lines: list[str], line_num: int) -> bool:
    """Return whether a Rust public item has `///` / `/**` docs before it.

    Blank lines and attributes (for example `#[component]`) between docs and
    the item are allowed. Comments are intentionally inspected in raw lines.
    """
    k = line_num - 2  # zero-based previous line
    while k >= 0:
        previous = lines[k].strip()
        if not previous:
            k -= 1
            continue
        if previous.startswith("///") and not previous.startswith("////"):
            return True
        if previous.startswith("/**") and not previous.startswith("/***"):
            return True
        if previous.startswith("#[") or previous.startswith("#!["):
            k -= 1
            continue
        if previous.endswith("*/"):
            if previous.startswith("//"):
                return False
            if previous.startswith("/*"):
                return previous.startswith("/**") and not previous.startswith("/***")

            scan = k - 1
            while scan >= 0:
                earlier = lines[scan].strip()
                if earlier.startswith("/**") and not earlier.startswith("/***"):
                    return True
                if earlier.startswith("/*"):
                    return False
                scan -= 1
            return False
        return False
    return False


def _scan_line_by_line(
    filepath: Path,
    lines: list[str],
    pattern: str,
    flags: int,
    pattern_def: dict[str, Any],
    issues: list[Issue],
) -> None:
    """逐行扫描 (跳过注释 + exclude_lines, 模块级 helper).

    Args:
        filepath: 文件路径
        lines: 源码行列表
        pattern: 正则 pattern
        flags: re flags
        pattern_def: pattern 定义
        issues: 追加目标 list
    """
    exclude_lines = pattern_def.get("exclude_lines", [])
    guarded_excludes = [p for p in exclude_lines if not _facade().guard_pattern(p, "exclude_lines")]
    if _facade().guard_pattern(pattern, "main/line"):
        return
    for line_num, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("//"):
            continue
        if any(re.search(ex_pat, line) for ex_pat in guarded_excludes):
            continue
        try:
            for match in re.finditer(pattern, line, flags):
                issues.append(_make_issue(filepath, line_num, match.start() + 1, pattern_def))
        except re.error:
            continue
