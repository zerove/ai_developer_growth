"""文件行数门禁排除：命中路径仅跳过文件行数类，函数行数等照常拦截。"""

from pathlib import Path

from tools.scripts.hooks.baseline import (
    _apply_file_line_exclusion,
    _filter_file_line_issues,
    _is_file_line_excluded,
    _load_issue_baseline,
    _save_issue_baseline,
    prune_stale_baseline_entries,
)
from tools.scripts.hooks.baseline_ratchet import _apply_baseline_ratchet

FILE_LINE = {"type": "structure", "message": "文件超过 300 行 (实际 999 行)", "line": 1}
FUNC_LINE = {"type": "structure", "message": "函数超过 50 行 (实际 99 行)", "line": 5}
SEC = {"type": "security", "message": "疑似硬编码密钥", "line": 9}


def test_excluded_paths_match_three_groups():
    assert _is_file_line_excluded(Path("scripts/search-server.py"))
    assert _is_file_line_excluded(Path("extensions/vscode-adg/extension.js"))
    assert _is_file_line_excluded(Path("extensions/vscode-adg/src/extension.ts"))
    assert _is_file_line_excluded(Path("examples/ai-demo/main.py"))
    assert not _is_file_line_excluded(Path("tools/scripts/foo.py"))
    assert _is_file_line_excluded(Path("/repo/scripts/search-server.py"))


def test_ai_dev_framework_revoked_not_excluded():
    """ADR-142 日落：框架四文件拆分后撤销豁免，文件行数问题不再被剔除。"""
    p = "ai-dev-framework/src/ai_dev_framework/scan.py"
    assert not _is_file_line_excluded(Path(p))
    assert _filter_file_line_issues(p, [FILE_LINE, FUNC_LINE, SEC]) == [FILE_LINE, FUNC_LINE, SEC]
    r = _apply_file_line_exclusion(p, {"issues": [FILE_LINE], "passed": False})
    assert r["issues"] == [FILE_LINE] and r["passed"] is False


def test_only_file_line_issues_dropped_function_line_kept():
    kept = _filter_file_line_issues("scripts/search-server.py", [FILE_LINE, FUNC_LINE, SEC])
    assert kept == [FUNC_LINE, SEC]
    assert _filter_file_line_issues("tools/scripts/foo.py", [FILE_LINE]) == [FILE_LINE]


def test_apply_exclusion_passed_recovery():
    r = _apply_file_line_exclusion("extensions/vscode-adg/x.js", {"issues": [FILE_LINE], "passed": False})
    assert r["issues"] == [] and r["passed"] is True
    r2 = _apply_file_line_exclusion("extensions/vscode-adg/x.js", {"issues": [FUNC_LINE], "passed": False})
    assert r2["issues"] == [FUNC_LINE] and r2["passed"] is False


def test_save_and_load_roundtrip_excludes_entry(tmp_path):
    bl = tmp_path / "b.json"
    _save_issue_baseline(
        bl,
        [
            (Path("scripts/search-server.py"), {"issues": [FILE_LINE]}),
            (Path("tools/scripts/foo.py"), {"issues": [FILE_LINE]}),
            (Path("examples/a/b.py"), {"issues": [FUNC_LINE]}),
        ],
    )
    loaded = _load_issue_baseline(bl)
    assert loaded is not None
    assert "scripts/search-server.py" not in loaded
    assert loaded["tools/scripts/foo.py"]  # 非排除路径照常登记
    assert loaded["examples/a/b.py"]  # 函数行数不清零


def test_load_strips_stale_file_line_entry_and_prune_removes(tmp_path):
    import json

    bl = tmp_path / "b.json"
    bl.write_text(
        json.dumps(
            {
                "version": 1,
                "files": {
                    "extensions/vscode-adg/extension.js": {"structure:文件超过 N 行 (实际 N 行)": 1},
                    "tools/scripts/hooks/baseline.py": {"structure:文件超过 N 行 (实际 N 行)": 1},
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    loaded = _load_issue_baseline(bl)
    assert loaded is not None and "extensions/vscode-adg/extension.js" not in loaded
    assert prune_stale_baseline_entries(bl) == 1  # 仅清文件行数条目，真实存在的非排除文件不误清
    assert "tools/scripts/hooks/baseline.py" in json.loads(bl.read_text())["files"]


def test_ratchet_exempts_file_line_but_not_function_line(tmp_path):
    bl = tmp_path / "b.json"
    bl.write_text('{"version": 1, "files": {"tools/scripts/other.py": {"x:y": 1}}}', encoding="utf-8")
    results = [
        (Path("scripts/search-server.py"), {"issues": [FILE_LINE], "passed": False}),
        (Path("examples/a/b.py"), {"issues": [FUNC_LINE], "passed": False}),
    ]
    filtered, _, _ = _apply_baseline_ratchet(results, bl)
    assert filtered[0][1]["passed"] is True and filtered[0][1]["issues"] == []
    assert filtered[1][1]["passed"] is False and filtered[1][1]["issues"] == [FUNC_LINE]


def test_ratchet_empty_baseline_still_applies_file_line_exclusion(tmp_path):
    """空基线（0 存量）时排除路径的文件行数问题仍须被剔除。

    复现 Constraints Gate 失败：仓库基线已收敛为 0 files / 0 issues 后,
    _load_issue_baseline 返回 {}, 此前 `if not existing_baseline: return`
    短路使排除失效, 三个排除文件 (search-server.py / extension.ts /
    extension.js) 的文件行数问题直接冒泡成门禁失败。
    """
    bl = tmp_path / "b.json"
    bl.write_text('{"version": 1, "files": {}}', encoding="utf-8")
    results = [
        (Path("scripts/search-server.py"), {"issues": [FILE_LINE], "passed": False}),
        (Path("extensions/vscode-adg/src/extension.ts"), {"issues": [FILE_LINE], "passed": False}),
        (Path("extensions/vscode-adg/extension.js"), {"issues": [FILE_LINE], "passed": False}),
        (Path("tools/scripts/foo.py"), {"issues": [FILE_LINE], "passed": False}),
    ]
    filtered, exempt, _ = _apply_baseline_ratchet(results, bl)
    assert exempt == 0
    assert filtered[0][1]["passed"] is True and filtered[0][1]["issues"] == []
    assert filtered[1][1]["passed"] is True and filtered[1][1]["issues"] == []
    assert filtered[2][1]["passed"] is True and filtered[2][1]["issues"] == []
    # 非排除路径在空基线下照常拦截, 不得顺带放行
    assert filtered[3][1]["passed"] is False and filtered[3][1]["issues"] == [FILE_LINE]
    # 空基线结果即最终结果, 不新建基线文件 (仍为 0 存量形态)
    assert bl.read_text(encoding="utf-8").strip() == '{"version": 1, "files": {}}'
