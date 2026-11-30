"""link_auditor 必须排除 .venv/缓存/VCS 目录，避免 .venv 包自带 .md 破坏断链。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("link_auditor", REPO_ROOT / "tools" / "scripts" / "link_auditor.py")
assert spec is not None and spec.loader is not None
la = importlib.util.module_from_spec(spec)
spec.loader.exec_module(la)


def test_build_index_excludes_venv_and_caches(tmp_path: Path) -> None:
    (tmp_path / ".venv" / "site-packages" / "pkg").mkdir(parents=True)
    (tmp_path / ".venv" / "site-packages" / "pkg" / "README.md").write_text("[[../../../tools/x.py]]", encoding="utf-8")
    (tmp_path / ".mypy_cache").mkdir()
    (tmp_path / ".mypy_cache" / "junk.md").write_text("[[nope]]", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "ok.md").write_text("# ok", encoding="utf-8")

    idx = la._build_index(str(tmp_path))
    assert "ok" in idx
    assert not any(".venv" in k or ".venv" in v for k, v in idx.items()), "`.venv` 不应进入索引"
    assert not any(".mypy_cache" in k or ".mypy_cache" in v for k, v in idx.items())
    assert ".venv" in la.EXCLUDED_DIRS
