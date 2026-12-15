"""hooks_runner 子模块到门面的属性解析器薄包装（ADR-103/106，模板见 _resolve_template）。"""

from __future__ import annotations

from tools.scripts._resolve_template import FacadeResolver

_resolver = FacadeResolver(
    "tools.scripts.hooks_runner",
    main_markers=frozenset({"_build_handlers", "main"}),
    main_filename="hooks_runner.py",
    cache_facade=True,
    fallback="caller_module",
    resolver_module_name=__name__,
)
_resolve_attr = _resolver.resolve_attr
_facade = _resolver.facade
_is_hooks_runner_main = _resolver._is_main

__all__ = ["_facade", "_resolve_attr"]
