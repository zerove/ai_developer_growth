"""Auto-fix apply helpers."""

from __future__ import annotations

import re
from pathlib import Path

from .models import FixResult


def _flag_only_fixes(
    filepath: Path,
    content: str,
    rule_id: str,
    pattern: str,
    description: str,
) -> list[FixResult]:
    """Find flag-only issues that cannot be auto-fixed."""
    results: list[FixResult] = []
    for match in re.finditer(pattern, content, re.MULTILINE):
        line_num = content[: match.start()].count("\n") + 1
        results.append(
            FixResult(
                file=str(filepath),
                rule_id=rule_id,
                line=line_num,
                original=match.group(),
                fixed="[MANUAL FIX REQUIRED]",
                description=description,
            )
        )
    return results


def _apply_replacement(
    filepath: Path,
    content: str,
    original_content: str,
    rule_id: str,
    pattern: str,
    replacement: str,
    description: str,
) -> tuple[str, list[FixResult]]:
    """Apply regex replacement and return updated content + results."""
    results: list[FixResult] = []
    new_content, count = re.subn(pattern, replacement, content, flags=re.MULTILINE)
    if count == 0:
        return content, results

    for match in re.finditer(pattern, original_content, re.MULTILINE):
        line_num = original_content[: match.start()].count("\n") + 1
        fixed_line = re.sub(pattern, replacement, match.group(), count=1)
        results.append(
            FixResult(
                file=str(filepath),
                rule_id=rule_id,
                line=line_num,
                original=match.group(),
                fixed=fixed_line,
                description=description,
            )
        )
    return new_content, results
