"""单文件≤300 行检查 (P2#9 step1)。"""

from __future__ import annotations

from tools.scripts.rules_engine.complexity_checker import check_python_complexity

RULES = {"thresholds": {}}


def test_file_over_300_flagged() -> None:
    lines = ["# x"] * 301
    issues = check_python_complexity(lines, RULES, "big.py")
    assert any(i.rule_id == "python-too-many-lines-in-file" for i in issues)


def test_file_under_300_ok() -> None:
    lines = ["# x"] * 300
    issues = check_python_complexity(lines, RULES, "ok.py")
    assert not any(i.rule_id == "python-too-many-lines-in-file" for i in issues)


def test_threshold_configurable() -> None:
    lines = ["# x"] * 50
    issues = check_python_complexity(lines, {"thresholds": {"max_lines_per_file": 10}}, "x.py")
    assert any(i.rule_id == "python-too-many-lines-in-file" for i in issues)
