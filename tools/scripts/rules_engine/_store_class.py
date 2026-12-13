"""store 类核心：CheckStore 装配与连接生命周期（ADR-132 拆分）。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ._store_cache import _StoreCacheMixin
from ._store_resolver import _resolve_attr
from ._store_runs import _StoreRunMixin
from ._store_schema import _default_db_path
from ._store_trends import _StoreTrendMixin

__all__ = ["CheckStore"]


class CheckStore(_StoreRunMixin, _StoreCacheMixin, _StoreTrendMixin):
    """统一检查存储：运行记录、文件结果、增量缓存、趋势快照。"""

    conn: sqlite3.Connection
    db_path: str

    def __init__(self, db_path: str | Path | None = None) -> None:
        resolved = db_path if db_path is not None else _default_db_path()
        self.db_path = str(resolved)
        self.conn = _resolve_attr("get_connection")(self.db_path)

    def close(self) -> None:
        """关闭数据库连接。

        同时从连接注册表移除: `get_connection` 按路径缓存连接, 若把已关闭的
        连接留在注册表里, 下一次同路径 `CheckStore(...)` 会拿到**已关闭**的连接,
        后续所有读写抛 "Cannot operate on a closed database" —— 表现为缓存
        静默失效（每次都退化成完整检查）甚至更糟的错误噪声。
        """
        _resolve_attr("close_connection")(self.db_path)
