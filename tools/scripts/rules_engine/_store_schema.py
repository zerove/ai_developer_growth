"""Rules store 的 schema/签名/时间辅助函数。"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = 2


def _now_iso() -> str:
    """当前时间 ISO 格式（SQLite 排序友好）。"""
    return datetime.now().isoformat()


def _create_quality_tables(conn: sqlite3.Connection) -> None:
    """创建质量运行/文件结果/规则违规表（与 dashboard 兼容）。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS quality_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            total_files INTEGER,
            total_errors INTEGER,
            total_warnings INTEGER,
            total_info INTEGER,
            passed_files INTEGER,
            failed_files INTEGER,
            report_json TEXT
        )
        """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS file_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER,
            file_path TEXT,
            language TEXT,
            errors INTEGER,
            warnings INTEGER,
            info INTEGER,
            passed BOOLEAN,
            issues_json TEXT,
            FOREIGN KEY (run_id) REFERENCES quality_runs(id)
        )
        """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS rule_violations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER,
            rule_id TEXT,
            severity TEXT,
            count INTEGER,
            FOREIGN KEY (run_id) REFERENCES quality_runs(id)
        )
        """)


def _create_cache_tables(conn: sqlite3.Connection) -> None:
    """创建增量缓存与趋势快照表。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS check_cache (
            file_path TEXT NOT NULL,
            mtime REAL NOT NULL,
            size INTEGER NOT NULL,
            rules_hash TEXT NOT NULL DEFAULT '',
            language TEXT,
            passed BOOLEAN,
            errors INTEGER,
            warnings INTEGER,
            info INTEGER,
            issues_json TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (file_path, mtime, size, rules_hash)
        )
        """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS trend_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp REAL NOT NULL,
            total_files INTEGER,
            total_issues INTEGER,
            errors INTEGER,
            warnings INTEGER,
            info INTEGER,
            categories_json TEXT,
            rule_counts_json TEXT,
            languages_json TEXT,
            semantic_issues INTEGER,
            hallucination_findings INTEGER
        )
        """)


def _default_db_path() -> str:
    """统一存储默认路径：优先 [tool.adg].trend_db 配置。"""
    try:
        from tools.scripts.app_config import get_path

        return str(get_path("trend_db", Path("adg_quality.db")))
    except Exception:  # noqa: BLE001 -- 配置读取边界，失败回退默认 db 路径
        return "adg_quality.db"


def _migrate_schema(conn: sqlite3.Connection) -> None:
    """增量 schema 迁移（按 user_version 逐步升级）。

    v1 → v2: check_cache 增加 rules_hash 列（缓存失效维度）。
    旧库已有条目的 rules_hash 填空串（视为未知规则版本，下次运行
    因签名不匹配自然重查），避免整表丢弃。
    """
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version < 2:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(check_cache)").fetchall()}
        # 表尚不存在时跳过（全新库由 _create_cache_tables 直接建 v2 schema）
        if cols and "rules_hash" not in cols:
            conn.execute("ALTER TABLE check_cache ADD COLUMN rules_hash TEXT NOT NULL DEFAULT ''")
        conn.commit()
