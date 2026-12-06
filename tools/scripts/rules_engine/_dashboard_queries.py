"""Dashboard SQLite 查询辅助。"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, cast


def get_trend_data(conn: sqlite3.Connection, limit: int = 30) -> list[dict[str, Any]]:
    """Get quality trend data for charts."""
    rows = conn.execute(
        """SELECT timestamp, total_files, total_errors, total_warnings,
                  passed_files, failed_files
           FROM quality_runs ORDER BY id DESC LIMIT ?""",
        (limit,),
    ).fetchall()
    return [
        {
            "timestamp": r[0],
            "total_files": r[1],
            "errors": r[2],
            "warnings": r[3],
            "passed": r[4],
            "failed": r[5],
        }
        for r in reversed(rows)
    ]


def get_latest_report(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """Get the most recent full report."""
    row = conn.execute("SELECT report_json FROM quality_runs ORDER BY id DESC LIMIT 1").fetchone()
    if row and row[0]:
        return cast(dict[str, Any], json.loads(row[0]))
    return None


def get_language_stats(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Get language breakdown from the latest run."""
    latest_id = conn.execute("SELECT MAX(id) FROM quality_runs").fetchone()[0]
    if not latest_id:
        return []
    rows = conn.execute(
        """SELECT language, SUM(errors), SUM(warnings), SUM(info)
           FROM file_results WHERE run_id = ? GROUP BY language""",
        (latest_id,),
    ).fetchall()
    return [
        {
            "language": r[0],
            "errors": r[1] or 0,
            "warnings": r[2] or 0,
            "info": r[3] or 0,
        }
        for r in rows
    ]


def get_comparison(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """Compare latest run with the run from ~7 days ago (week-over-week)."""
    latest = conn.execute(
        "SELECT id, total_errors, total_warnings, timestamp FROM quality_runs ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not latest:
        return None
    prev = conn.execute(
        """SELECT id, total_errors, total_warnings, timestamp
           FROM quality_runs
           WHERE timestamp <= datetime(?, '-7 days')
           ORDER BY id DESC LIMIT 1""",
        (latest[3],),
    ).fetchone()
    if not prev:
        prev = conn.execute(
            "SELECT id, total_errors, total_warnings, timestamp FROM quality_runs ORDER BY id DESC LIMIT 1 OFFSET 1"
        ).fetchone()
    if not prev:
        return None

    def pct(a: int, b: int) -> float:
        if b == 0:
            return 100.0 if a > 0 else 0.0
        return round((a - b) / b * 100, 1)

    return {
        "current_errors": latest[1],
        "previous_errors": prev[1],
        "errors_change": pct(latest[1], prev[1]),
        "current_warnings": latest[2],
        "previous_warnings": prev[2],
        "warnings_change": pct(latest[2], prev[2]),
        "current_timestamp": latest[3],
        "previous_timestamp": prev[3],
    }
