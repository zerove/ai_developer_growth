"""rule_docs_mapper 的查询辅助。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast


def query_mapping(rule_id: str, mapping_path: Path | None = None) -> list[dict[str, str]]:
    """查询单条规则的关联文档。"""
    # 同 rebuild_mapping: 必须在调用时读 MAPPING_CACHE, 否则
    # monkeypatch 无法替换它 (见上方说明)。
    if mapping_path is None:
        from .rule_docs_mapper import MAPPING_CACHE

        mapping_path = MAPPING_CACHE
    if not mapping_path.exists():
        print("Mapping not found. Run with --rebuild first.")
        return []
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    return cast(list[dict[str, str]], mapping.get(rule_id, []))
