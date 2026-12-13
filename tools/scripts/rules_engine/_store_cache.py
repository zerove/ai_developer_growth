"""store 缓存域混入：增量缓存与历史裁剪（ADR-132 拆分）。"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any

from ._store_schema import _now_iso

__all__ = ["_StoreCacheMixin"]


class _StoreCacheMixin:
    """增量缓存域方法混入；属性由门面类 _StoreClassCore 声明。"""

    conn: sqlite3.Connection
    db_path: str

    # ── 增量缓存 ──────────────────────────────────────────────

    def get_cached_result(
        self,
        file_path: str,
        mtime: float,
        size: int,
        rules_hash: str = "",
    ) -> dict[str, Any] | None:
        """按 mtime+size+rules_hash 取缓存。命中返回结果 dict，未命中返回 None。

        rules_hash 来自 compute_rules_signature()；规则变化后旧键不再匹配，
        自然失效并重查，避免吃到陈旧结果。
        """
        row = self.conn.execute(
            """SELECT language, passed, errors, warnings, info, issues_json
               FROM check_cache
               WHERE file_path = ? AND mtime = ? AND size = ? AND rules_hash = ?""",
            (file_path, mtime, size, rules_hash),
        ).fetchone()
        if not row:
            return None
        return {
            "language": row[0],
            "passed": bool(row[1]),
            "errors": row[2],
            "warnings": row[3],
            "info": row[4],
            "issues": json.loads(row[5]) if row[5] else [],
        }

    def set_cached_result(
        self,
        file_path: str,
        mtime: float,
        size: int,
        result: dict[str, Any],
        rules_hash: str = "",
        commit: bool = True,
    ) -> None:
        """写入/更新某文件的缓存结果（键含规则签名）。

        commit=False 时只留在事务里, 由调用方批量提交 —— 逐文件 commit 会触发
        一次fsync, N 个文件即N 次。项目自测 (perf_benchmark.py) 记录过冷缓存下
        启用缓存反而比不启用慢 6.5 倍 (21.5s vs 3.3s), 逐文件 fsync 是主因之一。
        """
        issues = result.get("issues", [])
        self.conn.execute(
            """INSERT OR REPLACE INTO check_cache
               (file_path, mtime, size, rules_hash, language, passed, errors,
                warnings, info, issues_json, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                file_path,
                mtime,
                size,
                rules_hash,
                result.get("language", "unknown"),
                1 if result.get("passed", False) else 0,
                result.get("errors", 0),
                result.get("warnings", 0),
                result.get("info", 0),
                json.dumps(issues, ensure_ascii=False),
                _now_iso(),
            ),
        )
        if commit:
            self.conn.commit()

    def commit(self) -> None:
        """提交当前事务中累积的所有写入。"""
        self.conn.commit()

    def get_cached_files(self) -> list[dict[str, Any]]:
        """列出所有缓存条目（文件路径、mtime、size、错误数）。"""
        rows = self.conn.execute(
            """SELECT file_path, mtime, size, errors, warnings, info FROM check_cache"""
        ).fetchall()
        return [
            {
                "file_path": r[0],
                "mtime": r[1],
                "size": r[2],
                "errors": r[3],
                "warnings": r[4],
                "info": r[5],
            }
            for r in rows
        ]

    def cache_hit_rate(self) -> dict[str, int]:
        """返回缓存统计：缓存文件数、缓存问题总数。"""
        total = self.conn.execute("SELECT COUNT(*) FROM check_cache").fetchone()[0]
        total_issues = self.conn.execute(
            "SELECT COALESCE(SUM(errors + warnings + info), 0) FROM check_cache"
        ).fetchone()[0]
        return {"cached_files": total, "cached_issues": total_issues}

    def prune_history(self, retention_days: int = 90) -> int:
        """裁剪运行历史（quality_runs/file_results/rule_violations），返回删除的运行数。

        E 项改进：trend.db 此前无限增长（实测 quality_runs 3238 行 /
        file_results 58946 行）。按时间窗保留最近 N 天，删除后 VACUUM
        回收空间。check_cache 的裁剪仍走 prune_cache（按条数）。
        """
        # timestamp 列存 ISO 字符串（_now_iso），ISO 格式字典序即时间序，
        # 直接用字符串比较即可正确裁剪
        cutoff = (datetime.now() - timedelta(days=retention_days)).isoformat()
        rows = self.conn.execute("SELECT id FROM quality_runs WHERE timestamp < ?", (cutoff,)).fetchall()
        if not rows:
            return 0
        ids = [r[0] for r in rows]
        # 逐条参数化删除（ids 来自本表主键查询，无注入面；
        # 避免 f-string 拼 IN 占位符触发 SQL 注入规则误报）
        deleted = 0
        for rid in ids:
            self.conn.execute("DELETE FROM file_results WHERE run_id = ?", (rid,))
            self.conn.execute("DELETE FROM rule_violations WHERE run_id = ?", (rid,))
            cursor = self.conn.execute("DELETE FROM quality_runs WHERE id = ?", (rid,))
            deleted += cursor.rowcount
        self.conn.commit()
        if deleted:
            # WAL 模式下先 checkpoint 再 VACUUM，确保空间真正归还操作系统
            self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            self.conn.execute("VACUUM")
        return deleted

    def prune_cache(self, keep: int = 500) -> int:
        """裁剪缓存，保留最近 keep 条（按时间戳），返回删除条数。"""
        cursor = self.conn.execute(
            """DELETE FROM check_cache WHERE rowid IN (
                  SELECT rowid FROM check_cache ORDER BY updated_at DESC LIMIT -1 OFFSET ?
              )""",
            (keep,),
        )
        self.conn.commit()
        return cursor.rowcount
