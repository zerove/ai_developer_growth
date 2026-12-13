"""phase_runner 状态域（ADR-128 拆分真源）。

持有 _full_* 共享状态（list 本体同一性跨门面/子模块不变；Path/Namespace
标量赋值经门面镜像同步，见 _phase_runner_state.sync_state）。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.scripts.language_registry import Language

_full_args: argparse.Namespace | None = None
_full_path: Path = Path(".")
_full_langs: list[Language] = []


def sync_state() -> tuple[argparse.Namespace | None, Path]:
    """把本模块 _full_args/_full_path 镜像到门面模块属性（标量同步）。"""
    import sys

    facade = sys.modules.get("tools.scripts.hooks.phase_runner")
    if facade is not None and facade is not sys.modules[__name__]:
        setattr(facade, "_full_args", _full_args)
        setattr(facade, "_full_path", _full_path)
    return _full_args, _full_path


__all__ = ["_full_args", "_full_langs", "_full_path", "sync_state"]
