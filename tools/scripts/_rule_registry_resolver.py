"""rule_registry 门面属性解析器（ADR-139）。"""

from __future__ import annotations

import inspect
import sys
from typing import Any

_FACADE = "tools.scripts.rule_registry"


def _resolve_attr(name: str) -> Any:
    facade = sys.modules.get(_FACADE)
    if facade is not None and hasattr(facade, name):
        return getattr(facade, name)
    frame = inspect.currentframe()
    if frame is None or frame.f_back is None:
        raise AttributeError(name)
    caller = sys.modules[frame.f_back.f_globals["__name__"]].__dict__
    if name in caller:
        return caller[name]
    raise AttributeError(name)


__all__ = ["_resolve_attr"]
