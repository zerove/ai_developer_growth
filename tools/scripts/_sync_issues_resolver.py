"""sync_issues 子模块到门面的属性解析器薄包装（ADR-103，模板见 _resolve_template）。"""

from __future__ import annotations

from tools.scripts._resolve_template import FacadeResolver

_resolver = FacadeResolver(
    "tools.scripts.sync_issues",
    main_markers=frozenset({"GitHubProjectsSync", "main"}),
    main_filename="sync_issues.py",
    cache_facade=False,
    fallback="import_facade",
    facade_fallback="none",
    resolver_module_name=__name__,
)
_resolve_attr = _resolver.resolve_attr
_facade = _resolver.facade
_is_sync_main = _resolver._is_main

__all__ = ["_facade", "_resolve_attr"]
