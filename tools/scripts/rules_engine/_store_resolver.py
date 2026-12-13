"""store 跨域互调门面解析器真源（ADR-132 模式新建）。

子模块经本模块按名读取门面 ``tools.scripts.rules_engine.store``
的当前属性，使测试对门面符号（CheckStore 及其内部函数
``_record_run`` / ``get_connection`` / ``close_connection`` /
``init_db`` / ``_connections``）的替换（patch / monkeypatch.setattr）
在真实调用路径生效；解析失败抛 AttributeError 而非静默回退假对象。
"""

from __future__ import annotations

import sys
from typing import Any

_FACADE_NAME = "tools.scripts.rules_engine.store"


def _resolve_attr(name: str) -> Any:
    """按名读取门面 store 的当前属性（ADR-103 解析器模式）。"""
    facade = sys.modules.get(_FACADE_NAME)
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    raise AttributeError(name)


__all__ = ["_resolve_attr"]
