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
