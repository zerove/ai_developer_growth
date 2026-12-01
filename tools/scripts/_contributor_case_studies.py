"""案例研究统计辅助。"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any


def analyze_case_studies(cases_dir: Path) -> dict[str, Any]:
    """统计案例研究数量、项目类型、AI 工具栈和效率提升。"""
    if not cases_dir.exists():
        return {
            "total": 0,
            "by_type": {},
            "by_tool": {},
            "avg_boost": 0,
            "max_boost": 0,
        }

    total = 0
    by_type: Counter[str] = Counter()
    by_tool: Counter[str] = Counter()
    boosts: list[float] = []

    for case_file in cases_dir.glob("*.md"):
        if case_file.name in ["README.md", "INDEX.md"]:
            continue
        content = case_file.read_text(encoding="utf-8")
        total += 1

        type_match = re.search(r"项目类型[：:]\s*([^\n|]+)", content)
        if type_match:
            by_type[type_match.group(1).strip()] += 1

        tool_match = re.search(r"AI 工具栈[：:]\s*([^\n|]+)", content)
        if tool_match:
            by_tool[tool_match.group(1).strip()] += 1

        boost_match = re.search(r"效率提升[：:]\s*([\d.]+)x", content)
        if boost_match:
            boosts.append(float(boost_match.group(1)))

    return {
        "total": total,
        "by_type": dict(by_type),
        "by_tool": dict(by_tool),
        "avg_boost": round(sum(boosts) / len(boosts), 1) if boosts else 0,
        "max_boost": max(boosts) if boosts else 0,
    }
