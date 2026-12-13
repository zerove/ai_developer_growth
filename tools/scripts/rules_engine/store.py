"""统一 SQLite 存储层：检查历史、增量缓存、趋势快照。

集中管理所有质量检查的持久化：
- check_runs: 每次检查运行的摘要（替代 dashboard.quality_runs）
- file_results: 每个文件的检查结果明细
- check_cache: 文件级增量缓存（mtime + size + rules_hash 未变则复用）
- trend_snapshots: 质量趋势快照（替代 quality_trends JSON 文件）

用法:
    from tools.scripts.rules_engine.store import CheckStore

    store = CheckStore(db_path)
    store.record_run(report)
    cached = store.get_cached_results("path/to/file.py", mtime, size)
"""

from __future__ import annotations

from ._store_class import CheckStore as CheckStore
from ._store_connection import _connections as _connections
from ._store_connection import close_connection as close_connection
from ._store_connection import get_connection as get_connection
from ._store_connection import init_db as init_db
from ._store_records import _insert_file_results as _insert_file_results
from ._store_records import _insert_rule_violations as _insert_rule_violations
from ._store_records import _record_run as _record_run
from ._store_records import record_run as record_run
from ._store_schema import SCHEMA_VERSION as SCHEMA_VERSION
from ._store_signature import compute_rules_signature as compute_rules_signature

CheckStore.__module__ = __name__

__all__ = [
    "SCHEMA_VERSION",
    "CheckStore",
    "_connections",
    "_insert_file_results",
    "_insert_rule_violations",
    "_record_run",
    "close_connection",
    "compute_rules_signature",
    "get_connection",
    "init_db",
    "record_run",
]
