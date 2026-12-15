"""rule_registry 门面属性解析器薄包装（ADR-139，模板见 _resolve_template）。"""

from __future__ import annotations

from tools.scripts._resolve_template import FacadeResolver

_resolver = FacadeResolver(
    "tools.scripts.rule_registry",
    fallback="caller_globals",
    resolver_module_name=__name__,
)
_resolve_attr = _resolver.resolve_attr

__all__ = ["_resolve_attr"]
