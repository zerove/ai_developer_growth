"""chaos_experiment_runner 子模块到门面的属性解析器（ADR-103/110 解析器模式）。

子模块经本函数读取门面 ``tools.scripts.chaos_experiment_runner`` 的当前
属性，使测试对门面 ``config``/``client``/``time`` 的替换（字符串 patch）
在真实调用路径生效。

门面注册键随加载通道而异：全名导入时键为全名；``python -m`` 形态下门面
以 ``__main__`` 注册。候选键依次为全名与 ``__main__``；取 ``__main__`` 时
须正向判定其确为本门面（具 ``ChaosExperimentRunner`` 与 ``main`` 且
``__file__`` 指向 ``chaos_experiment_runner.py``），避免误取其他入口。
解析结果模块级缓存，后续调用复用同一对象，保住 patch 面同一性。
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType
from typing import Any

_FACADE_NAME = "tools.scripts.chaos_experiment_runner"
_FACADE_CACHE: ModuleType | None = None


def _is_chaos_runner_main(mod: ModuleType) -> bool:
    """正向判定 __main__ 模块确为 chaos_experiment_runner 门面。"""
    if not (hasattr(mod, "ChaosExperimentRunner") and hasattr(mod, "main")):
        return False
    file = getattr(mod, "__file__", None)
    return bool(file) and Path(str(file)).name == "chaos_experiment_runner.py"


def _facade() -> Any:
    """解析门面模块对象（带模块级缓存，候选键见模块文档）。"""
    global _FACADE_CACHE
    if _FACADE_CACHE is not None:
        return _FACADE_CACHE
    facade = sys.modules.get(_FACADE_NAME)
    if facade is None:
        main_mod = sys.modules.get("__main__")
        if main_mod is not None and _is_chaos_runner_main(main_mod):
            facade = main_mod
    if facade is None:
        facade = sys.modules[__name__]
    _FACADE_CACHE = facade
    return facade


def _resolve_attr(name: str) -> Any:
    """经门面解析符号；门面无此属性时回退调用方子模块绑定，两者皆缺失才抛错。"""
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
