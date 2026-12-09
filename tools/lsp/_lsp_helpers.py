"""ADG LSP server 辅助函数。"""

from __future__ import annotations

import hashlib
from pathlib import Path


def _content_hash(path: Path) -> str:
    """计算文件内容哈希（SHA-256），用于诊断缓存失效判定。"""
    return hashlib.sha256(path.read_bytes()).hexdigest()
