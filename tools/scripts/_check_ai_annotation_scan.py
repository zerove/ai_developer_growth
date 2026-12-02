"""AI 标注检查扫描。"""

from __future__ import annotations

from pathlib import Path

from ._check_ai_annotation_constants import TARGET_EXTENSIONS


def _scan_path(path: str | Path) -> list[Path]:
    """递归扫描 path 下后缀在 TARGET_EXTENSIONS 内的文件.

    V2.19 P3-20 拆分: 从 _collect_files (B=8) 抽出.
    """
    return [f for f in Path(path).rglob("*") if f.is_file() and f.suffix in TARGET_EXTENSIONS]
