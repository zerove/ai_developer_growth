"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

import contextlib
import json
from pathlib import Path
from typing import Any


def merge_anti_patterns(
    base_patterns: list[dict[str, Any]], custom_patterns: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Merge custom anti-patterns over base ones by ID.

    Custom patterns with an ID matching a base pattern override it
    (via `severity_override` when present, else full replacement);
    new IDs are appended. Returns a new list — the returned list never
    aliases base_patterns (ADR-034 copy semantics).
    """
    if not custom_patterns:
        return list(base_patterns)

    base_ids = {p["id"] for p in base_patterns}
    merged: list[dict[str, Any]] = []
    for p in base_patterns:
        match = next((cp for cp in custom_patterns if cp["id"] == p["id"]), None)
        if match is None:
            merged.append(p)
        elif "severity_override" in match:
            overridden = dict(p)
            overridden["severity"] = match["severity_override"]
            merged.append(overridden)
        else:
            merged.append(match)
    merged.extend(cp for cp in custom_patterns if cp["id"] not in base_ids)
    return merged


def superseded_rule_ids(patterns: list[dict[str, Any]]) -> set[str]:
    """Collect rule IDs declared as superseded by the given patterns."""
    superseded: set[str] = set()
    for pattern in patterns:
        value = pattern.get("supersedes", [])
        if isinstance(value, str):
            superseded.add(value)
        else:
            superseded.update(item for item in value if isinstance(item, str))
    return superseded


def load_cache(cache_file: Path) -> dict[str, str]:
    """Load a JSON dict cache from disk; empty dict on missing/corrupt file."""
    if not cache_file.exists():
        return {}
    try:
        result: dict[str, str] = json.loads(cache_file.read_text())
        return result
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(cache_file: Path, cache: dict[str, str]) -> None:
    """Persist a JSON dict cache to disk."""
    with contextlib.suppress(OSError):
        cache_file.write_text(json.dumps(cache))


class SeverityCountsMixin:
    """Provides error_count / warning_count / info_count from an issues list."""

    issues: list[Any]

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")

    @property
    def info_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "info")
