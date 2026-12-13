"""未使用变量赋值收集器（自 _ast_fixer_strategies 扫描循环抽出，见 ADR-120）。

扫描循环与原 ``_fix_unused_variables`` 命中判定逐字对应，仅把
跳过集合与收集逻辑落为本模块级函数；方法本体保留在策略混入内
只做 FixResult 构造。被 tests/test_ast_fixer* 覆盖。
"""

from __future__ import annotations

import re

_SKIP_NAMES = frozenset(
    {
        "self",
        "cls",
        "i",
        "j",
        "k",
        "n",
        "x",
        "y",
        "e",
        "ex",
        "result",
        "data",
        "value",
    }
)


def _find_unused_assignments(content: str, lines: list[str]) -> list[tuple[int, str, str]]:
    """收集未使用赋值行（行号、缩进、变量名），对应原扫描循环的命中判定。"""
    found: list[tuple[int, str, str]] = []
    for i, line in enumerate(lines, 1):
        match = re.match(r"^(\s*)(\w+)\s*=\s*.+$", line)
        if match:
            indent = match.group(1)
            var_name = match.group(2)
            if var_name.startswith("_") or var_name.isupper():
                continue
            if var_name in _SKIP_NAMES:
                continue
            other_uses = content.count(var_name) - 1
            if other_uses <= 0:
                found.append((i, indent, var_name))
    return found
