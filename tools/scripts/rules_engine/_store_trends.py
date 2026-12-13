"""store 趋势域混入：趋势快照读写（ADR-132 拆分）。"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

__all__ = ["_StoreTrendMixin"]


class _StoreTrendMixin:
    """趋势快照域方法混入；属性由门面类 _StoreClassCore 声明。"""

    conn: sqlite3.Connection
    db_path: str

    # ── 趋势快照 ──────────────────────────────────────────────

    def add_snapshot(self, snapshot: dict[str, Any]) -> int:
        """写入一条趋势快照，返回 id。"""
        cursor = self.conn.execute(
            """INSERT INTO trend_snapshots
               (timestamp, total_files, total_issues, errors, warnings, info,
                categories_json, rule_counts_json, languages_json,
                semantic_issues, hallucination_findings)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                snapshot.get("timestamp", 0.0),
                snapshot.get("total_files", 0),
                snapshot.get("total_issues", 0),
                snapshot.get("errors", 0),
                snapshot.get("warnings", 0),
                snapshot.get("info", 0),
                json.dumps(snapshot.get("categories", {}), ensure_ascii=False),
                json.dumps(snapshot.get("rule_counts", {}), ensure_ascii=False),
                json.dumps(snapshot.get("languages", {}), ensure_ascii=False),
                snapshot.get("semantic_issues", 0),
                snapshot.get("hallucination_findings", 0),
            ),
        )
        self.conn.commit()
        return cursor.lastrowid or 0

    def get_snapshots(self, limit: int = 100) -> list[dict[str, Any]]:
        """按时间倒序返回快照。"""
        rows = self.conn.execute(
            """SELECT timestamp, total_files, total_issues, errors, warnings, info,
                      categories_json, rule_counts_json, languages_json,
                      semantic_issues, hallucination_findings
               FROM trend_snapshots ORDER BY timestamp DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        return [
            {
                "timestamp": r[0],
                "total_files": r[1],
                "total_issues": r[2],
                "errors": r[3],
                "warnings": r[4],
                "info": r[5],
                "categories": json.loads(r[6]) if r[6] else {},
                "rule_counts": json.loads(r[7]) if r[7] else {},
                "languages": json.loads(r[8]) if r[8] else {},
                "semantic_issues": r[9],
                "hallucination_findings": r[10],
            }
            for r in rows
        ]

    def clear_snapshots(self) -> None:
        """清空全部趋势快照。"""
        self.conn.execute("DELETE FROM trend_snapshots")
        self.conn.commit()
