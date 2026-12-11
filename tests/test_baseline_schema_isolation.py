"""基线单源回归测试（ADR-091）。

基线已收敛为棘轮计数 schema 单一模型：旧明细 dict 格式被显式报错
（不再静默跳过），棘轮 int 计数被管理器真实消费（计数差比较）。
棘轮加载器对旧格式文件仍防御性跳过（不崩溃、零虚假豁免）。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.scripts.config.models import BaselineConfig
from tools.scripts.hooks.domain_checks import (
    _apply_baseline_ratchet,
    _load_issue_baseline,
)
from tools.scripts.hooks.baseline import _issue_key
from tools.scripts.quality_gate import BaselineError, BaselineManager
from tools.scripts.rules_engine.models import CheckResult, Issue


def test_schema_a_file_is_treated_as_empty_by_ratchet_loader(tmp_path: Path) -> None:
    """schema A (files 值为 dict) 喂给棘轮加载器: 不崩溃, 视为空基线。"""
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps(
            {
                "version": 1,
                "files": {
                    "a.py": {
                        "R1:1:0": {
                            "rule_id": "R1",
                            "line": 1,
                            "column": 0,
                            "severity": "warning",
                            "message": "msg",
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    loaded = _load_issue_baseline(baseline)
    # 不崩溃, 且 dict 值全部被跳过 → 无任何计数
    assert loaded is not None
    assert all(counts == {} for counts in loaded.values())
    # 棘轮入口 (domain_checks.py:359) 同样不崩溃, 且零豁免
    results = [
        (
            Path("a.py"),
            {
                "passed": False,
                "issues": [{"type": "structure", "message": "函数超过 10 行 (实际 20 行)"}],
            },
        )
    ]
    filtered, exempt, _note = _apply_baseline_ratchet(results, baseline)
    assert exempt == 0
    assert filtered[0][1]["issues"]  # 问题全部保留, 无虚假豁免


def test_ratchet_count_schema_consumed_as_real_counts(tmp_path: Path) -> None:
    """棘轮计数 (files 值为 int) 为唯一基线模型: 管理器真实消费计数比较。

    基线含两键: 命中当前问题键的计数 1 (同键同量 → 不新增),
    另一键计数 1 而当前无此问题 (→ fixed 1)。"""
    baseline_file = tmp_path / "quality-gate-baseline.json"
    r1_key = _issue_key({"type": "R1", "message": "msg"})
    baseline_file.write_text(
        json.dumps(
            {
                "version": "1.0",
                "files": {"a.py": {r1_key: 1, "structure:函数超过 10 行": 1}},
            }
        ),
        encoding="utf-8",
    )
    manager = BaselineManager(BaselineConfig(path=str(baseline_file)))
    current = [
        CheckResult(
            file="a.py",
            issues=[
                Issue(
                    rule_id="R1",
                    severity="warning",
                    category="style",
                    file="a.py",
                    line=1,
                    message="msg",
                )
            ],
        )
    ]
    comparison = manager.compare_with_baseline(current)
    assert comparison["new"] == []
    assert comparison["fixed_count"] == 1
    assert comparison["unchanged_count"] == 1
    assert comparison["summary"]["new_count"] == 0
    assert comparison["summary"]["fixed_count"] == 1
    assert comparison["summary"]["unchanged_count"] == 1


def test_legacy_detail_schema_rejected_explicitly(tmp_path: Path) -> None:
    """旧明细 dict 格式 (schema A) 加载时显式报错, 不再静默降级为空基线。"""
    baseline_file = tmp_path / "legacy-baseline.json"
    baseline_file.write_text(
        json.dumps(
            {
                "version": 1,
                "files": {
                    "a.py": {
                        "R1:1:0": {
                            "rule_id": "R1",
                            "line": 1,
                            "column": 0,
                            "severity": "warning",
                            "message": "msg",
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    manager = BaselineManager(BaselineConfig(path=str(baseline_file)))
    with pytest.raises(BaselineError, match="旧明细格式"):
        manager.load_baseline(baseline_file)


def test_count_increase_counts_as_new(tmp_path: Path) -> None:
    """同键当前计数超过基线计数: 超出部分计为新增 (计数上升语义)。"""
    baseline_file = tmp_path / "baseline.json"
    r1_key = _issue_key({"type": "R1", "message": "msg"})
    baseline_file.write_text(
        json.dumps({"version": "1.0", "files": {"a.py": {r1_key: 1}}}),
        encoding="utf-8",
    )
    manager = BaselineManager(BaselineConfig(path=str(baseline_file)))
    issue = Issue(
        rule_id="R1",
        severity="warning",
        category="style",
        file="a.py",
        line=1,
        message="msg",
    )
    current = [CheckResult(file="a.py", issues=[issue, issue])]
    comparison = manager.compare_with_baseline(current)
    assert len(comparison["new"]) == 1
    assert comparison["summary"]["new_count"] == 1
    assert comparison["summary"]["unchanged_count"] == 1
