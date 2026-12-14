"""ast_fixer 跨域互调门面解析器真源（ADR-103 模式新建）。

子模块经本模块按名读取门面 ``tools.scripts.rules_engine.ast_fixer``
的当前属性，使测试对门面符号（类 ASTFixer 及其方法，如
_fix_empty_functions）的替换（patch / monkeypatch.setattr）在真实
调用路径生效；门面未加载时回退到实例类型自身属性（避免循环导入期
失败）。解析失败抛 AttributeError 而非静默回退假对象。

本解析器以字符串名解析，拼写错误到运行期才暴露；跨域调用点均由
tests/test_ast_fixer* 与 test_write_path_exit_code_acceptance 覆盖。
"""

from __future__ import annotations

import sys
from typing import Any, cast

_FACADE_NAME = "tools.scripts.rules_engine.ast_fixer"


def _resolve_attr(name: str) -> Any:
    """按名读取门面 ast_fixer 的当前属性（ADR-103 解析器模式）。"""
    facade = sys.modules.get(_FACADE_NAME)
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    raise AttributeError(name)


def _resolve_method(instance: object, name: str) -> Any:
    """把门面 ASTFixer 上名为 name 的方法解析为绑定到 instance 的方法。

    门面已加载时从门面类取当前属性（测试 patch 类属性时新值即返回，
    未 patch 时与 type(instance) 同一函数）；门面未加载时回退实例
    类型属性。返回绑定方法，调用方以函数形式 (args...) 调用。
    """
    facade = sys.modules.get(_FACADE_NAME)
    cls: type[object] | None = None
    if facade is not None and hasattr(facade, "ASTFixer"):
        cls = getattr(facade, "ASTFixer")
    if cls is None:
        cls = type(instance)
    if not hasattr(cls, name):
        raise AttributeError(name)
    func = getattr(cls, name)
    return cast(Any, func).__get__(instance, cls)


__all__ = ["_resolve_attr", "_resolve_method"]
