"""store 记录域：运行记录写入（ADR-132 拆分）。"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from ._store_resolver import _resolve_attr
from ._store_schema import _now_iso

__all__ = [
    "_insert_file_results",
    "_insert_rule_violations",
    "_record_run",
    "record_run",
]


def _record_run(
    conn: sqlite3.Connection,
    report: dict[str, Any],
    file_results: list[dict[str, Any]] | None = None,
) -> int:
    """在给定连接上记录一次检查运行（供 CheckStore 与模块级 record_run 复用）。"""
    summary = report.get("summary", {})
    cursor = conn.execute(
        """INSERT INTO quality_runs
           (timestamp, total_files, total_errors, total_warnings, total_info,
            passed_files, failed_files, report_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            _now_iso(),
            summary.get("total_files", 0),
            summary.get("errors", 0),
            summary.get("warnings", 0),
            summary.get("info", 0),
            summary.get("passed", 0),
            summary.get("failed", 0),
            json.dumps(report, ensure_ascii=False),
        ),
    )
    run_id = cursor.lastrowid or 0
    _resolve_attr("_insert_file_results")(conn, run_id, file_results or report.get("results", []))
    _resolve_attr("_insert_rule_violations")(conn, run_id, report.get("results", []))
    conn.commit()
    return run_id


def _insert_file_results(conn: sqlite3.Connection, run_id: int, file_results: list[dict[str, Any]]) -> None:
    """写入逐文件结果。"""
    if not file_results:
        return
    conn.executemany(
        """INSERT INTO file_results
           (run_id, file_path, language, errors, warnings, info, passed, issues_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                run_id,
                r.get("file", ""),
                r.get("language", "unknown"),
                r.get("errors", 0),
                r.get("warnings", 0),
                r.get("info", 0),
                1 if r.get("passed", False) else 0,
                json.dumps(r.get("issues", []), ensure_ascii=False),
            )
            for r in file_results
        ],
    )


def _insert_rule_violations(conn: sqlite3.Connection, run_id: int, results: list[dict[str, Any]]) -> None:
    """聚合规则违规计数。"""
    counts: dict[tuple[str, str], int] = {}
    for result in results:
        for issue in result.get("issues", []):
            key = (issue.get("rule_id", "unknown"), issue.get("severity", "info"))
            counts[key] = counts.get(key, 0) + 1
    if not counts:
        return
    conn.executemany(
        """INSERT INTO rule_violations (run_id, rule_id, severity, count)
           VALUES (?, ?, ?, ?)""",
        [(run_id, rule_id, severity, count) for (rule_id, severity), count in counts.items()],
    )


def record_run(conn: sqlite3.Connection, report: dict[str, Any]) -> int:
    """记录一次质量检查运行（兼容 dashboard 的模块级 API）。

    与 CheckStore.record_run 等价，供已有调用方（dashboard / 脚本）使用。
    """
    return _resolve_attr("_record_run")(conn, report)
