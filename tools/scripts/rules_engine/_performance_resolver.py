"""performance 跨域互调门面解析器真源（ADR-103 模式新建）。

子模块经本模块按名读取门面 ``tools.scripts.rules_engine.performance``
的当前属性，使测试对门面模块属性（如 ProcessPoolExecutor/
as_completed）的替换（patch / monkeypatch.setattr）在真实调用路径
生效；解析失败抛 AttributeError 而非静默回退假对象。

本解析器以字符串名解析，拼写错误到运行期才暴露；跨域调用点均由
tests/test_performance_extended.py 覆盖。
"""

from __future__ import annotations

import sys
from typing import Any

_FACADE_NAME = "tools.scripts.rules_engine.performance"


def _resolve_attr(name: str) -> Any:
    """按名读取门面 performance 的当前属性（ADR-103 解析器模式）。"""
    facade = sys.modules.get(_FACADE_NAME)
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    raise AttributeError(name)


__all__ = ["_resolve_attr"]
