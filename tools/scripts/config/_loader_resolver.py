"""config.loader 子模块到门面的属性解析器（ADR-103 解析器模式）。

子模块经本模块读取门面 ``tools.scripts.config.loader`` 的当前属性，使测试对
门面符号与全局配置状态（``_config_instance``/``_config_mtime``/``_config_path``/
``_config_lock``）的替换（直接赋值、patch/monkeypatch）在真实调用路径生效。
门面尚未加载时于调用期按需加载，不在导入期触发循环导入。
"""

from __future__ import annotations

import importlib
import sys
from types import ModuleType
from typing import Any

_FACADE_NAME = "tools.scripts.config.loader"


def _facade() -> ModuleType:
    """解析门面模块对象（ADR-103 解析器模式）；未加载时按需导入门面。"""
    facade = sys.modules.get(_FACADE_NAME)
    if facade is None:
        loaded = importlib.import_module(_FACADE_NAME)
        facade = sys.modules.get(_FACADE_NAME, loaded)
    return facade


def _resolve_attr(name: str) -> Any:
    """按名读取门面当前属性（ADR-103 解析器模式）。"""
    facade = _facade()
    if hasattr(facade, name):
        return getattr(facade, name)
    raise AttributeError(name)


def _set_attr(name: str, value: object) -> None:
    """按名写回门面属性，使全局配置状态单真源落在门面模块上。"""
    setattr(_facade(), name, value)


__all__ = ["_facade", "_resolve_attr", "_set_attr"]
