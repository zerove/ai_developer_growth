from __future__ import annotations

from pathlib import Path

import pytest

from tools.scripts.adg_cli.check import _check_pattern
from tools.scripts.adg_cli.core import Issue

PATTERN_DEF = {
    "id": "rs-missing-error-context",
    "name": "Error propagation without context",
    "pattern": r"(\?|Err\()",
    "message": "Bare ? operator loses error context, making debugging harder",
    "severity": "warning",
}


def _issues(source: str) -> list[Issue]:
    return _check_pattern(Path("sample.rs"), source, source.split("\n"), PATTERN_DEF)


def test_option_question_mark_is_skipped() -> None:
    assert _issues("fn foo() -> Option<i32> {\n    let x = bar()?;\n    Some(x)\n}\n") == []


def test_result_question_mark_is_reported() -> None:
    source = "fn foo() -> Result<i32, E> {\n    let x = bar()?;\n    Ok(x)\n}\n"
    issues = _issues(source)
    assert len(issues) == 1
    assert issues[0].line == 2


@pytest.mark.parametrize(
    "context_call",
    [
        '.context("ctx")',
        '.with_context(|| "ctx".to_string())',
        '.map_err(|e| e.context("ctx"))',
    ],
)
def test_question_mark_with_error_context_is_skipped(context_call: str) -> None:
    source = f"fn foo() -> Result<i32, E> {{\n    let x = bar(){context_call}?;\n    Ok(x)\n}}\n"
    assert _issues(source) == []


def test_nested_closure_result_does_not_inherit_outer_option() -> None:
    source = """fn foo() -> Option<i32> {
    let f = || -> Result<i32, E> {
        let x = bar()?;
        Ok(x)
    };
    None
}
"""
    issues = _issues(source)
    assert len(issues) == 1
    assert issues[0].line == 3


def test_closed_closure_before_option_question_mark_does_not_disable_skip() -> None:
    source = """fn foo() -> Option<i32> {
    let f = |x| x + 1;
    let x = bar()?;
    Some(x)
}
"""
    assert _issues(source) == []


def test_err_construction_remains_reported() -> None:
    source = "fn foo() -> Result<i32, E> {\n    Err(E::new())\n}\n"
    issues = _issues(source)
    assert len(issues) == 1
