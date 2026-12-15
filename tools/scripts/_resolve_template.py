"""门面属性解析器单一模板（ADR-103 解析器模式收敛真源）。

17 份手写解析器（release/audit_to_pr/rule_registry/supply/basic_checks/
misc_runner/phase_runner/secret_scanner/store/performance/ast_fixer/
semantic_checker/loader/hooks_runner/chaos/docker_build/sync_issues）
语义已收敛至本模板，每份旧模块仅保留薄包装绑定本模板工厂实例。

参数化维度（与 .venv/tmp_resolver_diff.md 差异表四轴一一对应）：

- ``facade_name``：门面全名（普通导入时 sys.modules 注册键）；
- ``main_markers``/``main_filename``：可选的 ``__main__`` 正向判定
  （标记符号集 + ``__file__`` 文件名），全名键缺失时经判定取用；
- ``cache_facade``：是否模块级缓存门面模块对象（仅 hooks_runner/chaos
  既有语义为缓存，含回退解析器自身的中毒缓存，一字不改）；
- ``fallback``：门面缺失/无属性时的回退策略——``"none"`` 直接抛错、
  ``"caller_globals"`` 调用方全局字典、``"caller_module"`` 调用方模块、
  ``"import_facade"`` 按需导入门面再解析；
- ``facade_fallback``：``_facade()`` 公开行为在门面不可达时的处置——
  ``"self"`` 返解析器模块自身、``"none"`` 返 None、``"import"`` 按需导入；
- ``resolve_method_class``：可选门面类名，供 ``resolve_method`` 解析绑定方法。

兼容要点：包装模块须以别名直绑 ``_resolve_attr = 实例.resolve_attr``
（不得加转发层），否则回退策略经检查帧取调用方全局时帧深漂移。
"""

from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, cast

_MAIN_KEY = "__main__"


class FacadeResolver:
    """参数化门面解析器（模板实例）。"""

    def __init__(
        self,
        facade_name: str,
        *,
        main_markers: frozenset[str] = frozenset(),
        main_filename: str | None = None,
        cache_facade: bool = False,
        fallback: str = "none",
        facade_fallback: str = "self",
        resolver_module_name: str | None = None,
        resolve_method_class: str | None = None,
    ) -> None:
        self.facade_name = facade_name
        self.main_markers = main_markers
        self.main_filename = main_filename
        self.cache_facade = cache_facade
        self.fallback = fallback
        self.facade_fallback = facade_fallback
        # 回退到解析器自身时按包装模块的注册名取对象（旧实现用 __name__，
        # 经别名直绑后 __name__ 为模板模块名，须以包装模块名为准）
        self.resolver_module_name = resolver_module_name or __name__
        self.resolve_method_class = resolve_method_class
        self._cache: ModuleType | None = None

    def _is_main(self, mod: ModuleType) -> bool:
        """正向判定 __main__ 模块确为本门面。"""
        if not self.main_markers:
            return False
        if not all(hasattr(mod, marker) for marker in self.main_markers):
            return False
        file = getattr(mod, "__file__", None)
        return bool(file) and Path(str(file)).name == self.main_filename

    def facade(self) -> Any:
        """解析门面模块对象；未加载时处置由 facade_fallback 决定。"""
        if self.cache_facade and self._cache is not None:
            return self._cache
        facade = sys.modules.get(self.facade_name)
        if facade is None and self.main_markers:
            main_mod = sys.modules.get(_MAIN_KEY)
            if main_mod is not None and self._is_main(main_mod):
                facade = main_mod
        if facade is None:
            if self.facade_fallback == "import":
                loaded = importlib.import_module(self.facade_name)
                facade = sys.modules.get(self.facade_name, loaded)
            elif self.facade_fallback == "none":
                return None
            else:  # "self"
                facade = sys.modules[self.resolver_module_name]
        if self.cache_facade:
            self._cache = facade
        return facade

    def resolve_attr(self, name: str) -> Any:
        """按名读取门面当前属性（每次调用实时读，不缓存属性值）。"""
        facade = self.facade()
        if facade is not None and hasattr(facade, name):
            return getattr(facade, name)
        return self._fallback_attr(name)

    def _fallback_attr(self, name: str) -> Any:
        """门面无此属性（或未加载）时的回退链（策略见类参数）。"""
        if self.fallback == "import_facade":
            facade = importlib.import_module(self.facade_name)
            if hasattr(facade, name):
                return getattr(facade, name)
            raise AttributeError(name)
        if self.fallback == "none":
            raise AttributeError(name)
        frame = inspect.currentframe()
        if frame is None or frame.f_back is None or frame.f_back.f_back is None:
            raise AttributeError(name)
        caller_name = frame.f_back.f_back.f_globals["__name__"]
        if self.fallback == "caller_globals":
            caller = sys.modules[caller_name].__dict__
            if name in caller:
                return caller[name]
            raise AttributeError(name)
        # "caller_module"
        caller_mod = sys.modules.get(caller_name)
        if caller_mod is not None and hasattr(caller_mod, name):
            return getattr(caller_mod, name)
        raise AttributeError(name)

    def set_attr(self, name: str, value: object) -> None:
        """按名写回门面属性（loader 专用面）。"""
        setattr(self.facade(), name, value)

    def resolve_method(self, instance: object, name: str) -> Any:
        """把门面类上名为 name 的方法解析为绑定到 instance 的方法。"""
        facade = sys.modules.get(self.facade_name)
        cls: type[object] | None = None
        class_name = self.resolve_method_class
        if facade is not None and class_name is not None and hasattr(facade, class_name):
            cls = getattr(facade, class_name)
        if cls is None:
            cls = type(instance)
        if not hasattr(cls, name):
            raise AttributeError(name)
        func = getattr(cls, name)
        return cast(Any, func).__get__(instance, cls)


__all__ = ["FacadeResolver"]
