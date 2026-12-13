"""门面属性解析器（ADR-103 解析器模式，detect 拆分专用）。

子模块经本函数读取门面 ``tools.scripts.adg_cli.detect`` 的当前属性，
使测试对门面符号的替换（patch/monkeypatch）在真实调用路径生效。
门面缺失时合成跨域视图（直接导入子模块的场景）：按需导入三域子模块
并合并其命名空间，使跨域互调（语言域→框架域）在门面缺席期仍可达。
"""

from __future__ import annotations

import sys
from typing import Any


class _SubmoduleView:
    """门面缺席期的跨域视图：属性按域子模块顺序解析，缺失抛 AttributeError。"""

    _DOMAINS = (
        "tools.scripts.adg_cli._detect_language",
        "tools.scripts.adg_cli._detect_frameworks",
        "tools.scripts.adg_cli._detect_yaml",
    )

    def __getattr__(self, name: str) -> Any:
        import importlib

        for domain_name in self._DOMAINS:
            module = importlib.import_module(domain_name)
            if hasattr(module, name):
                return getattr(module, name)
        raise AttributeError(name)


_VIEW: _SubmoduleView | None = None


def _facade() -> Any:
    """解析门面模块（ADR-103 解析器模式）：经门面读取被替换属性。

    门面未加载（直接导入子模块）时回退跨域视图单例，使子模块内
    跨域互调在门面缺席期仍可达；视图属性解析失败抛 AttributeError。
    """
    global _VIEW
    facade = sys.modules.get("tools.scripts.adg_cli.detect")
    if facade is not None:
        return facade
    if _VIEW is None:
        _VIEW = _SubmoduleView()
    return _VIEW


__all__ = ["_facade"]
