"""路径与语言探测别名测试: 自 test_common.py 拆出 (size ratchet)。"""

from __future__ import annotations

from pathlib import Path

from tools.scripts._common import (
    SeverityCountsMixin,
    detect_language,
    detect_language_from_file,
)


class _FakeIssue:
    def __init__(self, severity: str) -> None:
        self.severity = severity


class TestDetectLanguageAlias:
    def test_alias_is_detect_language(self) -> None:
        assert detect_language_from_file is detect_language

    def test_alias_typescript(self) -> None:
        assert detect_language_from_file(Path("test.ts")) == "typescript"

    def test_alias_unknown(self) -> None:
        assert detect_language_from_file(Path("x.xyz")) is None


class TestSeverityCountsMixin:
    def test_counts(self) -> None:
        class Result(SeverityCountsMixin):
            pass

        r = Result()
        r.issues = [
            _FakeIssue("error"),
            _FakeIssue("error"),
            _FakeIssue("warning"),
            _FakeIssue("info"),
        ]
        assert r.error_count == 2
        assert r.warning_count == 1
        assert r.info_count == 1

    def test_no_issues(self) -> None:
        class Result(SeverityCountsMixin):
            pass

        r = Result()
        r.issues = []
        assert r.error_count == 0
        assert r.warning_count == 0
        assert r.info_count == 0
