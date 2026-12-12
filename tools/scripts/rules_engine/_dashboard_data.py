"""仪表盘数据层：规则摘要/规则文档/DB 大小（自 dashboard 门面拆分；AST 逐字搬移）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

__all__ = ["_get_db_size", "_get_rule_docs", "_load_rules_summary"]


def _load_rules_summary() -> dict[str, Any]:
    """Load rules summary for all languages."""
    try:
        from tools.scripts.adg_cli.rules import load_rules_for_language
    except ImportError:
        return {"error": "ADG rules module not available"}

    languages = [
        "python",
        "javascript",
        "typescript",
        "rust",
        "go",
        "java",
        "ruby",
        "kotlin",
        "swift",
        "csharp",
        "php",
    ]
    summary: dict[str, int] = {}
    for lang_id in languages:
        try:
            r = load_rules_for_language(lang_id)
            summary[lang_id] = len(r.get("anti_patterns", [])) + len(r.get("security_patterns", []))
        except Exception as e:  # noqa: BLE001 -- 规则加载为动态边界，失败按语言记 -1 继续
            import logging

            logging.getLogger(__name__).debug(f"Failed to load rules for {lang_id}: {e}")
            summary[lang_id] = -1
    return summary


def _get_rule_docs(rule_id: str) -> dict[str, Any]:
    """Get related documentation for a specific rule."""
    from pathlib import Path

    mapping_path = Path(__file__).resolve().parent.parent.parent.parent / ".jcode" / "rule-docs-mapping.json"
    if not mapping_path.exists():
        return {
            "status": "ok",
            "rule_id": rule_id,
            "docs": [],
            "note": "No mapping cache found",
        }
    try:
        mapping = json.loads(mapping_path.read_text())
        docs = mapping.get(rule_id, [])
        return {"status": "ok", "rule_id": rule_id, "docs": docs, "count": len(docs)}
    except (OSError, json.JSONDecodeError, UnicodeDecodeError, AttributeError) as e:  # noqa: BLE001 -- 读取映射缓存 json 解析边界
        return {"status": "error", "message": f"Failed to read mapping: {e}"}


def _get_db_size(db_path: str) -> dict[str, Any]:
    """Get database file size info."""
    try:
        p = Path(db_path)
        if p.exists():
            return {"path": str(p.resolve()), "bytes": p.stat().st_size, "exists": True}
    except OSError as e:  # noqa: BLE001 -- stat 数据库文件大小的系统调用边界
        import logging

        logging.getLogger(__name__).debug(f"Failed to get DB size for {db_path}: {e}")
    return {"path": db_path, "bytes": 0, "exists": False}
