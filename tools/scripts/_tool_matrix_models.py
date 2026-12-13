"""AI Tool Matrix 模型数据域：ModelInfo 数据类（整类逐字搬移）。

消费须从门面 ``tools.scripts.update_ai_tool_matrix`` 导入。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ModelInfo:
    name: str
    provider: str
    current_version: str
    latest_version: str | None = None
    context_window: int = 0
    strengths: list[str] | None = None
    use_cases: list[str] | None = None
    limitations: str = ""
    pricing_tier: str = ""
    last_checked: str | None = None
    update_available: bool = False

    def __post_init__(self) -> None:
        if self.strengths is None:
            self.strengths = []
        if self.use_cases is None:
            self.use_cases = []
