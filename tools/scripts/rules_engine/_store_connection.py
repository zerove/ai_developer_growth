"""store 连接域：数据库初始化与连接注册表（ADR-132 拆分）。"""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

from ._store_resolver import _resolve_attr
from ._store_schema import (
    SCHEMA_VERSION,
    _create_cache_tables,
    _create_quality_tables,
    _default_db_path,
    _migrate_schema,
)

__all__ = [
    "_connections",
    "close_connection",
    "get_connection",
    "init_db",
]


def init_db(db_path: str = "") -> sqlite3.Connection:
    """初始化统一存储数据库，返回连接。

    Schema 与 dashboard 的 quality_runs 兼容（保留原表），并新增
    check_cache / trend_snapshots 表用于增量检查与趋势存储。
    """
    resolved = db_path or _default_db_path()
    if not db_path:
        # **默认路径**才自动建父目录: 默认落在 ~/.cache/adg/trend.db,
        # CI/新机器上该目录可能不存在 → sqlite 报 "unable to open database file"。
        # 显式传入的路径不建目录: "路径不可用" 应当被如实报错(db-maintain 的
        # "无法打开统一存储" 语义依赖这一点), 而不是被悄悄创建。
        parent = Path(resolved).expanduser().parent
        if str(parent) not in ("", "."):
            parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(resolved, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    _migrate_schema(conn)
    _create_quality_tables(conn)
    _create_cache_tables(conn)
    conn.execute("PRAGMA user_version = " + str(SCHEMA_VERSION))
    conn.commit()
    return conn


_connections: dict[str, sqlite3.Connection] = {}


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """获取（并缓存）统一数据库连接。

    同一路径返回同一连接，避免重复打开；线程安全由调用方保证
    （check_same_thread=False 供 FastAPI 使用）。
    """
    key = str(db_path) if db_path is not None else _default_db_path()
    connections = _resolve_attr("_connections")
    if key not in connections:
        connections[key] = _resolve_attr("init_db")(key)
    return connections[key]


def close_connection(db_path: str | Path | None = None) -> None:
    """关闭并移除缓存的连接。"""
    key = str(db_path) if db_path is not None else _default_db_path()
    connections = _resolve_attr("_connections")
    conn = connections.pop(key, None)
    if conn is not None:
        with contextlib.suppress(sqlite3.Error):
            conn.close()
