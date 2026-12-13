"""basic_checks patch 面解析器真源（ADR-130）。

子模块经本函数读取门面 ``tools.scripts.hooks.basic_checks`` 的当前属性，
使测试对门面符号的替换（字符串 patch / patch.object）在真实调用路径
生效；门面未加载时回退调用方子模块全局（沿 phase_runner 解析器形态）。
"""

from __future__ import annotations

import inspect
import sys
from typing import Any


def _resolve_attr(name: str) -> Any:
    facade = sys.modules.get("tools.scripts.hooks.basic_checks")
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    frame = inspect.currentframe()
    if frame is None or frame.f_back is None:
        raise AttributeError(name)
    caller_globals = sys.modules[frame.f_back.f_globals["__name__"]].__dict__
    if name in caller_globals:
        return caller_globals[name]
    raise AttributeError(name)


__all__ = ["_resolve_attr"]
