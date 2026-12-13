"""store 运行域混入：检查运行读取（ADR-132 拆分）。"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, cast

from ._store_resolver import _resolve_attr

__all__ = ["_StoreRunMixin"]


class _StoreRunMixin:
    """检查运行域方法混入；属性由门面类 _StoreClassCore 声明。"""

    conn: sqlite3.Connection
    db_path: str

    # ── 检查运行 ──────────────────────────────────────────────

    def record_run(self, report: dict[str, Any], file_results: list[dict[str, Any]] | None = None) -> int:
        """记录一次检查运行，返回 run_id。

        Args:
            report: 含 summary 的检查报告。
            file_results: 可选的逐文件结果，写入 file_results 表。
        """
        return _resolve_attr("_record_run")(self.conn, report, file_results)

    def get_latest_run(self) -> dict[str, Any] | None:
        """获取最近一次运行摘要。"""
        row = self.conn.execute("SELECT report_json FROM quality_runs ORDER BY id DESC LIMIT 1").fetchone()
        if row and row[0]:
            return cast(dict[str, Any], json.loads(row[0]))
        return None

    def get_run_history(self, limit: int = 30) -> list[dict[str, Any]]:
        """获取运行历史（不含完整报告）。"""
        rows = self.conn.execute(
            """SELECT id, timestamp, total_files, total_errors, total_warnings,
                      total_info, passed_files, failed_files
               FROM quality_runs ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        return [
            {
                "id": r[0],
                "timestamp": r[1],
                "total_files": r[2],
                "errors": r[3],
                "warnings": r[4],
                "info": r[5],
                "passed": r[6],
                "failed": r[7],
            }
            for r in rows
        ]

    def get_latest_file_results(self) -> list[dict[str, Any]]:
        """获取最近一次运行的逐文件结果。"""
        latest_id = self.conn.execute("SELECT MAX(id) FROM quality_runs").fetchone()[0]
        if not latest_id:
            return []
        rows = self.conn.execute(
            """SELECT file_path, language, errors, warnings, info, passed, issues_json
               FROM file_results WHERE run_id = ?""",
            (latest_id,),
        ).fetchall()
        return [
            {
                "file": r[0],
                "language": r[1],
                "errors": r[2],
                "warnings": r[3],
                "info": r[4],
                "passed": bool(r[5]),
                "issues": json.loads(r[6]) if r[6] else [],
            }
            for r in rows
        ]
