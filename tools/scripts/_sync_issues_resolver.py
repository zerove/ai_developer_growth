"""sync_issues 子模块到门面的属性解析器（ADR-103 模式）。

子模块经本函数读取门面 ``tools.scripts.sync_issues`` 的当前属性，使测试对
门面 ``Github``/``_SimpleCard``/``GitHubProjectsSync`` 及 CLI 函数的替换
（patch/monkeypatch）在真实调用路径生效。

门面注册键随加载通道而异：全名导入时键为全名；``python -m`` 形态下门面
以 ``__main__`` 注册。候选键依次为全名与 ``__main__``；取 ``__main__`` 时
须正向判定其确为本门面（具 ``GitHubProjectsSync`` 与 ``main`` 且
``__file__`` 指向 ``sync_issues.py``），避免误取其他入口。本解析器仅在
运行期调用，门面未加载时回退到导入门面模块，两者皆失败才抛错。
"""

from __future__ import annotations

import sys
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

_FACADE_NAME = "tools.scripts.sync_issues"


def _is_sync_main(mod: ModuleType) -> bool:
    """正向判定 __main__ 模块确为 sync_issues 门面。"""
    if not (hasattr(mod, "GitHubProjectsSync") and hasattr(mod, "main")):
        return False
    file = getattr(mod, "__file__", None)
    return bool(file) and Path(str(file)).name == "sync_issues.py"


def _facade() -> ModuleType | None:
    """解析门面模块对象（候选键见模块文档），未加载返 None。"""
    facade = sys.modules.get(_FACADE_NAME)
    if facade is not None:
        return facade
    main_mod = sys.modules.get("__main__")
    if main_mod is not None and _is_sync_main(main_mod):
        return main_mod
    return None


def _resolve_attr(name: str) -> Any:
    """经门面解析符号；门面无此属性时导入门面模块再解析，仍缺失才抛错。"""
    facade = _facade()
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    facade = import_module(_FACADE_NAME)
    if hasattr(facade, name):
        return getattr(facade, name)
    raise AttributeError(name)


__all__ = ["_facade", "_resolve_attr"]
