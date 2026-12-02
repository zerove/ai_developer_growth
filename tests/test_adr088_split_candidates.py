"""ADR-088 拆分候选扫描测试。"""

from __future__ import annotations

import json
from pathlib import Path

from tools.scripts.adr088_split_candidates import BASELINE_KEY, scan


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_scan_only_adr088_file_length_tasks_and_classifies(tmp_path: Path) -> None:
    _write(tmp_path / "pure_data.py", "A = 1\nB = {'x': 1}\n")
    _write(tmp_path / "helper.py", "def f():\n    return 1\n")
    _write(tmp_path / "core.py", "def f():\n    global x\n    return x\n")
    _write(tmp_path / "generated.py", "# @generated\nA = 1\n")
    _write(tmp_path / "app.ts", "export const x = 1;\n")
    _write(tmp_path / "other.py", "A = 1\n")

    baseline = {
        "version": 1,
        "files": {
            "pure_data.py": {BASELINE_KEY: 1},
            "helper.py": {BASELINE_KEY: 1, "type:使用 Any 类型": 1},
            "core.py": {BASELINE_KEY: 1},
            "generated.py": {BASELINE_KEY: 1},
            "app.ts": {BASELINE_KEY: 1},
            "other.py": {"type:使用 Any 类型": 1},
        },
    }
    _write(tmp_path / ".jcode" / "baseline.json", json.dumps(baseline, ensure_ascii=False))

    candidates = scan(tmp_path)

    assert [candidate.path for candidate in candidates] == [
        "app.ts",
        "core.py",
        "generated.py",
        "helper.py",
        "pure_data.py",
    ]
    by_path = {candidate.path: candidate for candidate in candidates}
    assert by_path["pure_data.py"].category == "pure_data"
    assert by_path["helper.py"].category == "self_contained_helper"
    assert by_path["helper.py"].self_contained_helpers == ["f"]
    assert by_path["core.py"].category == "core_logic"
    assert by_path["generated.py"].category == "generated"
    assert by_path["app.ts"].category == "ts_js"


def test_module_sentinels_disqualify_self_contained_helper(tmp_path: Path) -> None:
    _write(tmp_path / "mod.py", "def f():\n    return __file__\n")
    baseline = {"version": 1, "files": {"mod.py": {BASELINE_KEY: 1}}}
    _write(tmp_path / ".jcode" / "baseline.json", json.dumps(baseline))

    candidates = scan(tmp_path)

    assert len(candidates) == 1
    assert candidates[0].category == "core_logic"
    assert candidates[0].self_contained_helpers == []
