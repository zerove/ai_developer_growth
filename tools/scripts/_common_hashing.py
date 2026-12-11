"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

import hashlib
from pathlib import Path


def file_hash(filepath: Path) -> str:
    """Compute SHA256 hash of file content (truncated to 16 chars for cache keys)."""
    try:
        h = hashlib.sha256()
        h.update(filepath.read_bytes())
        return h.hexdigest()[:16]
    except (OSError, ValueError):
        return ""


def file_hash_full(filepath: Path) -> str:
    """Compute full SHA256 hash of file content (64 chars for content comparison)."""
    try:
        h = hashlib.sha256()
        h.update(filepath.read_bytes())
        return h.hexdigest()
    except (OSError, ValueError):
        return ""
