"""空函数体修复判定（自 _fix_empty_functions 抽出，见 ADR-120）。

扫描循环与原 ``_fix_empty_functions`` 判定逐字对应，仅把命中构造
落为本模块级函数；方法本体保留在策略混入内只做调用与返回。
被 tests/test_ast_fixer* 覆盖。判据细节见策略混入内 docstring。
"""

from __future__ import annotations

import re
from pathlib import Path

from tools.scripts.rules_engine.ast_parser import FileAST

from ._ast_fixer_models import FixResult


def _scan_empty_functions(content: str, ast_result: FileAST, filepath: Path) -> list[FixResult]:
    """扫描同行体/空体情形并构造修复项，对应原方法体逻辑。"""
    fixes: list[FixResult] = []
    lines = content.splitlines()

    for func in ast_result.functions:
        if func.body_lines > 1:
            continue
        # ADR-069: end_line == line 说明函数体与 def 同行 (``: ...``),
        # 此时已有体, 插入 pass 会直接破坏语法。
        if func.end_line <= func.line:
            continue
        func_line_idx = func.line - 1
        if not (0 <= func_line_idx < len(lines)):
            continue
        func_line = lines[func_line_idx]
        if func_line_idx + 1 < len(lines):
            next_line = lines[func_line_idx + 1].strip()
            if not next_line:
                indent = m.group(1) if (m := re.match(r"^(\s*)", func_line)) else ""
                fixes.append(
                    FixResult(
                        rule_id="fix-empty-function",
                        description=f"Add 'pass' to empty function '{func.name}'",
                        file=str(filepath),
                        line=func.line + 1,
                        column=0,
                        original="",
                        replacement=f"{indent}    pass",
                        confidence=0.9,
                        auto_safe=True,
                    )
                )

    return fixes
