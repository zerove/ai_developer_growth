from __future__ import annotations

from pathlib import Path

import pytest

from tools.scripts.adg_cli.check import _check_pattern
from tools.scripts.adg_cli.core import Issue

PATTERN_DEF = {
    "id": "rs-missing-doc-comments",
    "name": "Missing doc comments on public items",
    "pattern": r"pub\s+(?:fn|struct|enum|trait|mod)\s+\w+",
    "message": "Public API items should have doc comments for documentation",
    "severity": "info",
}


def _issues(source: str) -> list[Issue]:
    return _check_pattern(Path("sample.rs"), source, source.split("\n"), PATTERN_DEF)


@pytest.mark.parametrize(
    "source",
    [
        "pub fn foo() {}\n",
        "// regular\npub fn foo() {}\n",
        "//// regular\npub fn foo() {}\n",
        "/* regular */\npub fn foo() {}\n",
        "/*\n * regular\n */\npub fn foo() {}\n",
        "/* regular */\n#[component]\npub fn foo() {}\n",
    ],
)
def test_missing_doc_comments_still_reported(source: str) -> None:
    assert len(_issues(source)) == 1


@pytest.mark.parametrize(
    "source",
    [
        "/// docs\npub fn foo() {}\n",
        "/** docs */\npub fn foo() {}\n",
        "/**\n * docs\n */\npub fn foo() {}\n",
        "/// docs\n\n#[component]\n\npub fn foo() {}\n",
    ],
)
def test_doc_comments_suppress_missing_doc_issues(source: str) -> None:
    assert _issues(source) == []


def test_doc_block_open_with_extra_star_is_not_doc() -> None:
    assert len(_issues("/*** regular */\npub fn foo() {}\n")) == 1


def test_doc_block_multi_with_extra_star_is_not_doc() -> None:
    assert len(_issues("/***\n * regular\n */\npub fn foo() {}\n")) == 1
