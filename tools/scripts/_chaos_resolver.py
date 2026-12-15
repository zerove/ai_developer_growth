"""chaos_experiment_runner 子模块到门面的属性解析器薄包装（ADR-103/110，模板见 _resolve_template）。"""

from __future__ import annotations

from tools.scripts._resolve_template import FacadeResolver

_resolver = FacadeResolver(
    "tools.scripts.chaos_experiment_runner",
    main_markers=frozenset({"ChaosExperimentRunner", "main"}),
    main_filename="chaos_experiment_runner.py",
    cache_facade=True,
    fallback="caller_module",
    resolver_module_name=__name__,
)
_resolve_attr = _resolver.resolve_attr
_facade = _resolver.facade
_is_chaos_runner_main = _resolver._is_main

__all__ = ["_facade", "_resolve_attr"]
