"""docker_build 子模块到门面的属性解析器（ADR-103 解析器模式）。

子模块经本函数实时读取门面 ``tools.scripts.docker_build`` 的当前属性，
使测试对门面 ``run_cmd`` 的替换（字符串 patch 与 monkeypatch.setattr）
在子模块调用点生效。解析不缓存属性值，每次调用实时读门面模块对象，
避免导入时绑定到原实现。

门面注册键随加载通道而异：全名导入时键为全名；``python -m`` 形态下门面
以 ``__main__`` 注册。候选键依次为全名与 ``__main__``；取 ``__main__`` 时
须正向判定其确为本门面（具 ``run_cmd`` 与 ``main`` 且 ``__file__``
指向 ``docker_build.py``），避免误取其他入口。门面不可达时回退调用方
子模块全局（其已 from-import 同名符号），避免循环导入期失败。
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType
from typing import Any

_FACADE_NAME = "tools.scripts.docker_build"


def _is_docker_build_main(mod: ModuleType) -> bool:
    """正向判定 __main__ 模块确为 docker_build 门面。"""
    if not (hasattr(mod, "run_cmd") and hasattr(mod, "main")):
        return False
    file = getattr(mod, "__file__", None)
    return bool(file) and Path(str(file)).name == "docker_build.py"


def _facade() -> Any:
    """解析门面模块对象（候选键依次为全名与经正向判定的 __main__）。"""
    facade = sys.modules.get(_FACADE_NAME)
    if facade is not None:
        return facade
    main_mod = sys.modules.get("__main__")
    if main_mod is not None and _is_docker_build_main(main_mod):
        return main_mod
    return sys.modules[__name__]


def _resolve_attr(name: str) -> Any:
    """经门面实时解析符号；门面无此属性时回退调用方子模块绑定，两者皆缺失才抛错。"""
    import inspect

    facade = _facade()
    if facade is not sys.modules[__name__] and hasattr(facade, name):
        return getattr(facade, name)
    frame = inspect.currentframe()
    if frame is None or frame.f_back is None:
        raise AttributeError(name)
    caller_mod = sys.modules.get(frame.f_back.f_globals["__name__"])
    if caller_mod is not None and hasattr(caller_mod, name):
        return getattr(caller_mod, name)
    raise AttributeError(name)


__all__ = ["_facade", "_resolve_attr"]
