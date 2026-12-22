"""local_ci_trend 趋势汇总脚本测试。"""

from __future__ import annotations

import json
from pathlib import Path

from tools.scripts.local_ci_trend import _load_rows, main


def test_load_rows_skips_bad_lines(tmp_path: Path) -> None:
    p = tmp_path / "trend.jsonl"
    p.write_text(
        '{"ts":"t1","durations":{"test":1}}\nnot-json\n\n{"ts":"t2","durations":{"test":2}}\n', encoding="utf-8"
    )
    rows = _load_rows(p, last=10)
    assert [r["ts"] for r in rows] == ["t1", "t2"]


def test_main_reports_latest_and_slowest(tmp_path: Path, capsys) -> None:
    p = tmp_path / "trend.jsonl"
    rows = [
        {
            "ts": "t1",
            "sha": "aaa",
            "passed": 3,
            "total": 3,
            "failed": 0,
            "skipped": 0,
            "durations": {"test": 10, "lint": 1},
        },
        {
            "ts": "t2",
            "sha": "bbb",
            "passed": 2,
            "total": 3,
            "failed": 1,
            "skipped": 0,
            "durations": {"test": 30, "lint": 2},
        },
    ]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    rc = main(["--file", str(p), "--last", "10", "--top", "1"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "最新: t2" in out
    assert "失败 1" in out
    assert "- test: avg=20.0s max=30.0s last=30.0s" in out
    assert "lint" not in out  # top=1


def test_main_missing_file(tmp_path: Path, capsys) -> None:
    rc = main(["--file", str(tmp_path / "missing.jsonl")])
    out = capsys.readouterr().out
    assert rc == 1
    assert "趋势文件不存在" in out


def test_append_trend_writes_sha_and_durations(tmp_path: Path, monkeypatch) -> None:
    from tools.scripts._local_ci_mirror_groups import append_trend

    monkeypatch.setattr("tools.scripts._local_ci_mirror_groups._git_sha", lambda: "abc123")
    p = tmp_path / "trend.jsonl"

    class R:
        name = "test"
        duration = 1.234

    append_trend(p, {"passed": 1, "total": 1, "failed": 0, "skipped": 0, "ok": True}, [R()])
    row = json.loads(p.read_text(encoding="utf-8").strip())
    assert row["sha"] == "abc123"
    assert row["durations"] == {"test": 1.23}
    assert row["ok"] is True


def test_trend_delta_hint_uses_previous_row(tmp_path: Path) -> None:
    from tools.scripts._local_ci_mirror_groups import trend_delta_hint

    p = tmp_path / "trend.jsonl"
    p.write_text(json.dumps({"durations": {"test": 10.0, "lint": 1.0}}) + "\n", encoding="utf-8")

    class R:
        def __init__(self, name, duration, status="passed"):
            self.name = name
            self.duration = duration
            self.status = status

    hints = trend_delta_hint(p, [R("test", 12.5), R("lint", 0.5)])
    assert hints[0].startswith("趋势对比")
    assert any("test: 12.5s (+2.5s)" in h for h in hints)


def test_main_json_output(tmp_path: Path, capsys) -> None:
    p = tmp_path / "trend.jsonl"
    p.write_text(
        json.dumps({"ts": "t1", "passed": 1, "total": 1, "failed": 0, "skipped": 0, "durations": {"test": 3}}) + "\n",
        encoding="utf-8",
    )
    rc = main(["--file", str(p), "--json", "--top", "5"])
    out = capsys.readouterr().out
    assert rc == 0
    payload = json.loads(out)
    assert payload["count"] == 1
    assert payload["slowest"][0]["gate"] == "test"
