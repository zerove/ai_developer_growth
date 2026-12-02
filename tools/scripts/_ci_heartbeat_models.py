"""CI 心跳模型。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HealthVerdict:
    """一次心跳检查的结论。"""

    ok: bool
    reason: str
    detail: str = ""
    run_id: int | None = None
    ran_at: str | None = None
