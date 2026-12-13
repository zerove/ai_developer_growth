"""misc_runner patch 面解析器真源（ADR-103 模式）。

子模块经本函数读取门面 ``tools.scripts.hooks.misc_runner`` 的当前属性，
使测试对门面符号的替换（patch/monkeypatch）在真实调用路径生效；门面模块
尚未加载完成时回退到子模块自身全局（避免循环导入期失败）。
命名避让 ``_hooks_runner_forwarded`` 的 misc_runner 懒映射键：本模块为
``_misc_runner_resolver``，不与任何转发键同名，不遮蔽门面键解析。
"""

from __future__ import annotations

import inspect
import sys
from typing import Any


def _resolve_attr(name: str) -> Any:
    facade = sys.modules.get("tools.scripts.hooks.misc_runner")
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    # 门面未加载：转发回调用方模块全局（子模块已用 from-import 绑定同名符号）
    frame = inspect.currentframe()
    if frame is None or frame.f_back is None:
        raise AttributeError(name)
    caller_globals = sys.modules[frame.f_back.f_globals["__name__"]].__dict__
    if name in caller_globals:
        return caller_globals[name]
    raise AttributeError(name)


__all__ = ["_resolve_attr"]
