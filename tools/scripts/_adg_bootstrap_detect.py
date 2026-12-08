"""adg_bootstrap 语言探测辅助。"""

from __future__ import annotations

from pathlib import Path


def _detect_by_markers(target: Path, markers: dict[str, list[str]]) -> list[str]:
    """按 marker 文件检测语言 (模块级 helper).

    Args:
        target: 项目根目录
        markers: {lang: marker 文件列表}

    Returns:
        检测到的语言列表
    """
    found: list[str] = []
    for lang, files in markers.items():
        if any((target / f).exists() for f in files):
            found.append(lang)
    return found
