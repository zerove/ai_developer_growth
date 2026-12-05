"""AI Tool Matrix 解析辅助。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class SourceType(Enum):
    GITHUB_RELEASES = "github_releases"
    PYPI = "pypi"
    NPM = "npm"
    STATIC = "static"


@dataclass
class ToolInfo:
    name: str
    category: str
    current_version: str
    latest_version: str | None = None
    release_date: str | None = None
    source_url: str = ""
    source_type: SourceType = SourceType.STATIC
    description: str = ""
    pricing: str = ""
    last_checked: str | None = None
    update_available: bool = False


_KNOWN_TOOLS: set[str] = {
    "工具",
    "---",
    "jcode",
    "opencode",
    "Claude Code",
    "Cursor Agent",
    "GitHub Copilot CLI",
    "VS Code",
    "Cursor",
    "Windsurf",
    "Zed",
    "Cline",
    "v0.dev",
    "Perplexity AI",
    "AI-Context-Sync",
}

_IDE_TOOLS: set[str] = {"VS Code", "Cursor", "Windsurf", "Zed"}


def _is_tool_section_header(line: str) -> bool:
    """判断是否为工具段表头。"""
    return "AI Coding Agent Harness" in line or "编码代理框架" in line


def _is_known_tool(name: str) -> bool:
    """判断 name 是否在已知工具集合。"""
    return name in _KNOWN_TOOLS


def _build_tool_info(name: str, m: re.Match[str], line: str) -> ToolInfo:
    """从 re.Match 构造 ToolInfo。"""
    core_feature = m.group(2).strip()
    advantage = m.group(3).strip()
    audience = m.group(5).strip()
    category = "coding_agent" if "Agent" in line or "Agent" in name else ("ide" if name in _IDE_TOOLS else "utility")
    return ToolInfo(
        name=name,
        category=category,
        current_version="latest",
        description=f"{core_feature}. {advantage}",
        pricing=audience,
        last_checked=datetime.now().isoformat(),
    )
