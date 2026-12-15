"""semantic_checker 跨域互调门面解析器薄包装（ADR-103，模板见 _resolve_template）。"""

from __future__ import annotations

from tools.scripts._resolve_template import FacadeResolver

_resolver = FacadeResolver(
    "tools.scripts.rules_engine.semantic_checker",
    fallback="none",
    resolver_module_name=__name__,
    resolve_method_class="SemanticChecker",
)
_resolve_attr = _resolver.resolve_attr
_resolve_method = _resolver.resolve_method

__all__ = ["_resolve_attr", "_resolve_method"]
