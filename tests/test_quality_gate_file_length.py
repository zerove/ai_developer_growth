"""quality-gate 单文件行数棘轮 (P2#9 step2)。

存量超限文件由 ``.jcode/baseline.json`` 豁免；这里只验证检查器本身：
超过 ``MAX_FILE_LINES`` 必须报 structure issue，等于上限必须放行
（文件末尾的换行不应被算作额外一行）。
"""

from __future__ import annotations

from pathlib import Path

from tools.scripts.ai_quality_gate import MAX_FILE_LINES, check_structure_patterns


def test_file_over_limit_flagged(tmp_path: Path) -> None:
    target = tmp_path / "big.py"
    target.write_text("\n".join(["x = 1"] * (MAX_FILE_LINES + 1)) + "\n", encoding="utf-8")

    issues = check_structure_patterns(target)

    assert any("文件超过" in issue["message"] for issue in issues)


def test_file_at_limit_allowed(tmp_path: Path) -> None:
    target = tmp_path / "ok.py"
    target.write_text("\n".join(["x = 1"] * MAX_FILE_LINES) + "\n", encoding="utf-8")

    issues = check_structure_patterns(target)

    assert not any("文件超过" in issue["message"] for issue in issues)
