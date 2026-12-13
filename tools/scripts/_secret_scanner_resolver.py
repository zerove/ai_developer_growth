"""secret_scanner 子模块到门面的属性解析器（ADR-103 解析器模式）。

子模块经本函数读取门面 ``tools.scripts.secret_scanner`` 的当前属性，
使测试对门面符号的替换（patch/monkeypatch）在真实调用路径生效；
门面尚未加载完成时回退到调用方子模块全局（子模块已用显式导入绑定
同名符号），两者皆缺失才抛错。
"""

from __future__ import annotations

import sys
from typing import Any

_FACADE_NAME = "tools.scripts.secret_scanner"


def _resolve_attr(name: str) -> Any:
    """按名经门面解析符号当前属性（ADR-103 解析器模式）。"""
    facade = sys.modules.get(_FACADE_NAME)
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    # 门面未加载：转发回调用方模块全局（子模块已用 from-import 绑定同名符号）
    import inspect

    frame = inspect.currentframe()
    if frame is None or frame.f_back is None:
        raise AttributeError(name)
    caller_mod = sys.modules.get(frame.f_back.f_globals["__name__"])
    if caller_mod is not None and hasattr(caller_mod, name):
        return getattr(caller_mod, name)
    raise AttributeError(name)


__all__ = ["_resolve_attr"]
