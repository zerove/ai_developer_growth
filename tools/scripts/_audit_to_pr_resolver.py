"""audit_to_pr 门面属性解析器（ADR-138）。

子模块经本函数读取门面 audit_to_pr 的当前属性，使测试对门面符号/子模块的
替换（patch）在真实调用路径生效；门面未加载时回退调用方全局。
"""

from __future__ import annotations

import inspect
import sys
from typing import Any

_FACADE = "tools.scripts.audit_to_pr"


def _resolve_attr(name: str) -> Any:
    facade = sys.modules.get(_FACADE)
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    frame = inspect.currentframe()
    if frame is None or frame.f_back is None:
        raise AttributeError(name)
    caller = sys.modules[frame.f_back.f_globals["__name__"]].__dict__
    if name in caller:
        return caller[name]
    raise AttributeError(name)


__all__ = ["_resolve_attr"]
