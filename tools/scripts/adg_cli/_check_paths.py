"""ADG CLI 路径判断辅助。"""

from __future__ import annotations

import argparse
from pathlib import Path


def _is_test_file(fp: Path) -> bool:
    """Heuristically determine whether this is a test file."""
    parts = fp.parts
    name = fp.name
    return (
        "tests" in parts
        or "test" in parts
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name.endswith("_test.go")
        or name.endswith("Test.java")
        or name.endswith("Tests.cs")
        or name == "conftest.py"
    )


def _build_exclude_patterns(args: argparse.Namespace) -> list[str]:
    """从 CLI 参数构造排除 glob 列表。"""
    patterns: list[str] = list(getattr(args, "exclude", []) or [])
    if getattr(args, "exclude_tests", False):
        patterns += ["tests/*", "**/tests/*", "test_*", "*_test.py", "conftest.py"]
    return patterns
