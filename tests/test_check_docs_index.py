"""check_docs_index 测试。"""

from __future__ import annotations

from pathlib import Path

from tools.scripts.check_docs_index import main


def _write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_default_scope_checks_guides_and_devops(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("tools.scripts.check_docs_index.get_project_root", lambda: tmp_path)
    _write(tmp_path / "docs/guides/README.md", "## 导航\n- a.md\n")
    _write(tmp_path / "docs/guides/a.md", "# A\n")
    _write(tmp_path / "docs/devops/README.md", "## 导航\n- b.md\n")
    _write(tmp_path / "docs/devops/b.md", "# B\n")
    # outside default scope, should be ignored
    _write(tmp_path / "docs/tools/README.md", "## 导航\n")
    _write(tmp_path / "docs/tools/missing.md", "# M\n")

    rc = main([])
    out = capsys.readouterr().out
    assert rc == 0
    assert "docs/guides 与 docs/devops" in out


def test_all_detects_missing_and_skips_dirs(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("tools.scripts.check_docs_index.get_project_root", lambda: tmp_path)
    _write(tmp_path / "docs/tools/README.md", "## 导航\n| 文档 |\n|---|\n")
    _write(tmp_path / "docs/tools/missing.md", "# M\n")
    # skipped dirs
    _write(tmp_path / "docs/adr/README.md", "## 导航\n")
    _write(tmp_path / "docs/adr/ADR-999-test.md", "# ADR\n")

    rc = main(["--all"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "docs/tools/missing.md" in out
    assert "ADR-999-test.md" not in out


def test_non_index_readme_is_ignored(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("tools.scripts.check_docs_index.get_project_root", lambda: tmp_path)
    _write(tmp_path / "docs/misc/README.md", "# Just a readme\nNo index table\n")
    _write(tmp_path / "docs/misc/note.md", "# N\n")

    rc = main(["--all"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "索引覆盖完整" in out
