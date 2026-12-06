"""ADG CLI 路径判断辅助。"""

from __future__ import annotations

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
