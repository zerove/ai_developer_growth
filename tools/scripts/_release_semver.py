"""release 语义化版本辅助。"""

from __future__ import annotations


def parse_version(version: str) -> tuple[int, int, int]:
    """解析版本字符串为元组。"""
    version = version.lstrip("v")
    parts = version.split(".")
    while len(parts) < 3:
        parts.append("0")
    return int(parts[0]), int(parts[1]), int(parts[2])
