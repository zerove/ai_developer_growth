"""config.loader 子模块到门面的属性解析器薄包装（ADR-103，模板见 _resolve_template）。"""

from __future__ import annotations

from tools.scripts._resolve_template import FacadeResolver

_resolver = FacadeResolver(
    "tools.scripts.config.loader",
    fallback="import_facade",
    facade_fallback="import",
    resolver_module_name=__name__,
)
_resolve_attr = _resolver.resolve_attr
_facade = _resolver.facade
_set_attr = _resolver.set_attr

__all__ = ["_facade", "_resolve_attr", "_set_attr"]
