"""secret_scanner 子模块到门面的属性解析器薄包装（ADR-103，模板见 _resolve_template）。"""

from __future__ import annotations

from tools.scripts._resolve_template import FacadeResolver

_resolver = FacadeResolver(
    "tools.scripts.secret_scanner",
    fallback="caller_module",
    resolver_module_name=__name__,
)
_resolve_attr = _resolver.resolve_attr

__all__ = ["_resolve_attr"]
