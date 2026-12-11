"""Tests for _common git 增量获取真源 (ADR-093)。

自 test_common.py 拆出：原文件加入真源测试后超过 500 行测试文件上限
(test_test_file_size 门禁)。
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools.scripts._common import (
    git_changed_files,
    git_staged_files,
    git_unstaged_files,
    git_untracked_files,
)


class TestGitChangedFiles:
    """ADR-093: _common.git_changed_files 为增量获取唯一实现。"""

    @patch("tools.scripts._common.subprocess.run")
    def test_success_acmr_default(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="a.py\nb.rs\n", stderr="")
        files = git_changed_files("HEAD", cwd=tmp_path)
        assert files == [tmp_path / "a.py", tmp_path / "b.rs"]
        called = mock_run.call_args_list[0].args[0]
        assert "--diff-filter=ACMR" in called

    @patch("tools.scripts._common.subprocess.run")
    def test_no_filter_when_none(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="a.py\n", stderr="")
        git_changed_files("HEAD", diff_filter=None)
        called = mock_run.call_args_list[0].args[0]
        assert not any(a.startswith("--diff-filter") for a in called)

    @patch("tools.scripts._common.subprocess.run")
    def test_fallback_refs_first_success_stops(self, mock_run: MagicMock) -> None:
        mock_run.side_effect = [
            MagicMock(returncode=128, stdout="", stderr="bad ref"),
            MagicMock(returncode=0, stdout="fb.py\n", stderr=""),
        ]
        files = git_changed_files("bad-ref", fallback_refs=("HEAD", "main"))
        assert [p.name for p in files] == ["fb.py"]
        assert mock_run.call_count == 2

    @patch("tools.scripts._common.subprocess.run")
    def test_success_empty_does_not_fallback(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        files = git_changed_files("HEAD", fallback_refs=("main",))
        assert files == []
        assert mock_run.call_count == 1

    @patch("tools.scripts._common.subprocess.run")
    def test_all_refs_fail_returns_empty(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="fatal")
        assert git_changed_files("bad", fallback_refs=("HEAD",)) == []

    @patch("tools.scripts._common.subprocess.run")
    def test_timeout_returns_empty(self, mock_run: MagicMock) -> None:

        mock_run.side_effect = subprocess.TimeoutExpired(cmd="git", timeout=30)
        assert git_changed_files("HEAD") == []

    @patch("tools.scripts._common.subprocess.run")
    def test_git_missing_returns_empty(self, mock_run: MagicMock) -> None:
        mock_run.side_effect = FileNotFoundError
        assert git_changed_files("HEAD") == []

    @patch("tools.scripts._common.subprocess.run")
    def test_require_existing_filters(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="real.py\nghost.py\n", stderr="")
        (tmp_path / "real.py").touch()
        files = git_changed_files("HEAD", cwd=tmp_path, require_existing=True)
        assert files == [tmp_path / "real.py"]

    @patch("tools.scripts._common.subprocess.run")
    def test_staged_cached_arg(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="s.py\n", stderr="")
        files = git_staged_files(cwd=tmp_path)
        assert files == [tmp_path / "s.py"]
        assert "--cached" in mock_run.call_args_list[0].args[0]

    @patch("tools.scripts._common.subprocess.run")
    def test_unstaged_no_cached(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="u.py\n", stderr="")
        assert [p.name for p in git_unstaged_files()] == ["u.py"]
        assert "--cached" not in mock_run.call_args_list[0].args[0]

    @patch("tools.scripts._common.subprocess.run")
    def test_untracked_ls_files(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="new.py\n", stderr="")
        files = git_untracked_files(cwd=tmp_path)
        assert files == [tmp_path / "new.py"]
        called = mock_run.call_args_list[0].args[0]
        assert called[:3] == ["git", "ls-files", "--others"]

    @patch("tools.scripts._common.subprocess.run")
    def test_staged_failure_returns_empty(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="fatal")
        assert git_staged_files() == []
