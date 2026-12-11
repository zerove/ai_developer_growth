"""加载已入包的 context_sync 模块 (ADR-090 后为包内导入, 保留旧入口名供调用方零改动)。"""

from __future__ import annotations

from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / ".jcode" / "scripts"


def load_context_sync_module():
    """返回已入包的 context_sync 模块 (tools.scripts.agents.context_sync)。"""
    from tools.scripts.agents import context_sync

    return context_sync
