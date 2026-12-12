"""hooks_runner 子模块到门面的属性解析器（ADR-103/106 解析器模式）。

子模块经本函数读取门面 ``tools.scripts.hooks_runner`` 的当前属性，使测试
对门面符号的替换（patch/monkeypatch）在真实调用路径生效。

门面注册键随加载通道而异：
- ``import tools.scripts.hooks_runner``：键为全名；
- ``python -m tools.scripts.hooks_runner`` 或直跑脚本文件：门面以
  ``__main__`` 注册，全名键缺失。
故候选键依次为全名与 ``__main__``；取 ``__main__`` 时须正向判定其确为
本门面（具 ``_build_handlers`` 与 ``main`` 且 ``__file__`` 指向
``hooks_runner.py``），避免误取其他入口的 ``__main__``。解析结果在模块级
缓存 _FACADE_CACHE，后续调用复用同一对象，保住 patch 面同一性。
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType
from typing import Any

_FACADE_NAME = "tools.scripts.hooks_runner"
_FACADE_CACHE: ModuleType | None = None


def _is_hooks_runner_main(mod: ModuleType) -> bool:
    """正向判定 __main__ 模块确为 hooks_runner 门面。"""
    if not (hasattr(mod, "_build_handlers") and hasattr(mod, "main")):
        return False
    file = getattr(mod, "__file__", None)
    return bool(file) and Path(str(file)).name == "hooks_runner.py"


def _facade() -> Any:
    """解析门面模块对象（带模块级缓存）。

    候选键：全名优先，其次经正向判定的 ``__main__``；两者皆缺失时回退
    本解析器模块（直接导入子模块而无门面的场景，门面属性缺失将由
    ``_resolve_attr`` 显式报错，不作静默回退）。
    """
    global _FACADE_CACHE
    if _FACADE_CACHE is not None:
        return _FACADE_CACHE
    facade = sys.modules.get(_FACADE_NAME)
    if facade is None:
        main_mod = sys.modules.get("__main__")
        if main_mod is not None and _is_hooks_runner_main(main_mod):
            facade = main_mod
    if facade is None:
        facade = sys.modules[__name__]
    _FACADE_CACHE = facade
    return facade


def _resolve_attr(name: str) -> Any:
    """经门面解析符号。

    回退链（最少改动且不静默）：门面解析结果（全名/__main__ 正向判定，
    见 ``_facade``）属性优先；门面无此属性时回退调用方子模块绑定——
    此时门面尚未加载完备（循环导入期），子模块已用 from-import 绑定
    同名符号，经调用帧取调用方模块全局；两者皆缺失才抛 AttributeError。
    不再回退 ``sys.modules[__name__]``：本解析器模块不定义被解析符号。
    """
    import inspect

    facade = _facade()
    if hasattr(facade, name):
        return getattr(facade, name)
    frame = inspect.currentframe()
    if frame is None or frame.f_back is None:
        raise AttributeError(name)
    caller_mod = sys.modules.get(frame.f_back.f_globals["__name__"])
    if caller_mod is not None and hasattr(caller_mod, name):
        return getattr(caller_mod, name)
    raise AttributeError(name)


__all__ = ["_facade", "_resolve_attr"]
