"""防漂移断言：run_tests 路径与 pytest.ini testpaths 同源、test-fast 委托 hooks（ADR-143）。"""

from __future__ import annotations

import configparser
import re
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.scripts.hooks._basic_checks_config import _get_testpaths
from tools.scripts.hooks_runner import run_tests

REPO_ROOT = Path(__file__).resolve().parent.parent


def _read_ini_testpaths() -> list[str]:
    """读取仓库根 pytest.ini 的 [pytest] testpaths 真源。"""
    parser = configparser.ConfigParser()
    parser.read(REPO_ROOT / "pytest.ini", encoding="utf-8")
    raw = parser.get("pytest", "testpaths", fallback="")
    return [p.strip() for p in raw.replace("\n", " ").replace(",", " ").split() if p.strip()]


def _normalize(paths: list[str]) -> list[str]:
    """归一化路径：去掉尾部斜杠，便于与真源逐项比对。"""
    return [p.rstrip("/") for p in paths]


class TestRunTestsPathAlignment:
    """run_tests 展开路径须与 pytest.ini testpaths 真源一致。"""

    def test_get_testpaths_matches_pytest_ini(self) -> None:
        assert _normalize(_get_testpaths()) == _normalize(_read_ini_testpaths())

    @patch("tools.scripts.hooks.basic_checks.subprocess.run")
    def test_run_tests_expands_ini_testpaths(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(
            spec=subprocess.CompletedProcess,
            returncode=0,
            stdout="1 passed",
            stderr="",
        )
        passed, _output = run_tests()
        assert passed is True
        args = [str(a) for a in mock_run.call_args[0][0]]
        pytest_idx = args.index("pytest")
        expanded: list[str] = []
        for item in args[pytest_idx + 1 :]:
            if item.startswith("-"):
                break
            expanded.append(item)
        assert _normalize(expanded) == _normalize(_read_ini_testpaths())


class TestMakeTestFastDelegation:
    """Makefile 的 test-fast 目标体不再含裸 pytest 命令，且标注 ADR-143。"""

    def _test_fast_block(self) -> tuple[str, str]:
        lines = (REPO_ROOT / "Makefile").read_text(encoding="utf-8").splitlines()
        header_idx = next(i for i, line in enumerate(lines) if line.startswith("test-fast:"))
        body_lines: list[str] = []
        for line in lines[header_idx + 1 :]:
            if line.startswith("\t"):
                body_lines.append(line)
            elif line.strip() == "":
                break
            else:
                break
        return lines[header_idx], "\n".join(body_lines)

    def test_test_fast_no_bare_pytest(self) -> None:
        _header, body = self._test_fast_block()
        assert not re.search(r"pytest", body)

    def test_test_fast_delegates_to_make_test_with_adr(self) -> None:
        header, body = self._test_fast_block()
        assert "ADR-143" in header
        assert "$(MAKE)" in body
        assert re.search(r"\btest\b", body)
