"""update_stats 的辅助统计函数（拆分以满足文件行数门禁）。"""

from __future__ import annotations

import re
from pathlib import Path


def count_test_defs(root: Path) -> int:
    """统计测试函数定义数（`def test_`），与 CONSTRAINTS.md 基线口径一致。"""
    total = 0
    for name in ("tests", "ai-dev-framework/tests"):
        base = root / name
        if not base.exists():
            continue
        for path in base.rglob("test_*.py"):
            try:
                total += len(re.findall(r"^\s*def test_", path.read_text(encoding="utf-8"), re.MULTILINE))
            except OSError:
                continue
    return total
