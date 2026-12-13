"""AI Tool Matrix 加载域混入：配置/缓存加载与矩阵解析（方法体逐字搬移）。

消费须从门面 ``tools.scripts.update_ai_tool_matrix`` 导入组合类；
直接导入本混入将缺其他域方法。
常量 ``CONFIG_PATH``/``CACHE_PATH``/``MATRIX_PATH`` 一律在函数内经门面
（``tools.scripts.update_ai_tool_matrix``）解析当前属性，不在模块头绑定，
以便测试以字符串 patch 门面常量后方法读到替身路径。
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

from tools.scripts._common import load_cache, save_cache
from tools.scripts._tool_matrix_models import ModelInfo
from tools.scripts._tool_matrix_parse import ToolInfo, _build_tool_info, _is_known_tool, _is_tool_section_header


class _ToolMatrixLoadMixin:
    """加载域混入：_load_config/_load_cache/_save_cache/load_matrix/_parse_matrix/_parse_models/_parse_tools。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        tools: dict[str, ToolInfo]
        models: dict[str, ModelInfo]
        matrix_content: str
        config: dict[str, Any]
        cache: dict[str, Any]

    def _load_config(self) -> dict[str, Any]:
        import tools.scripts.update_ai_tool_matrix as _facade

        config_path = _facade.CONFIG_PATH
        if config_path.exists():
            result: dict[str, Any] = json.loads(config_path.read_text())
            return result
        return {}

    def _load_cache(self) -> dict[str, Any]:
        import tools.scripts.update_ai_tool_matrix as _facade

        return load_cache(_facade.CACHE_PATH)

    def _save_cache(self) -> None:
        import tools.scripts.update_ai_tool_matrix as _facade

        save_cache(_facade.CACHE_PATH, self.cache)

    def load_matrix(self) -> None:
        """Parse current matrix from markdown file."""
        import tools.scripts.update_ai_tool_matrix as _facade

        matrix_path = _facade.MATRIX_PATH
        if not matrix_path.exists():
            raise FileNotFoundError(f"Matrix file not found: {matrix_path}")

        self.matrix_content = matrix_path.read_text(encoding="utf-8")
        self._parse_matrix()

    def _parse_matrix(self) -> None:
        """Extract tool and model info from markdown."""
        self._parse_models()
        self._parse_tools()

    def _parse_models(self) -> None:
        """Parse models table from markdown."""
        model_pattern = r"\|\s*(\*\*.+?\*\*)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(\⭐+)"
        for match in re.finditer(model_pattern, self.matrix_content):
            name = match.group(1).strip("*")
            core_advantage = match.group(2).strip()
            use_cases = match.group(3).strip()
            limitations = match.group(4).strip()
            stars = len(match.group(5))

            # Extract provider from name
            provider = name.split()[0] if name else ""

            self.models[name] = ModelInfo(
                name=name,
                provider=provider,
                current_version="latest",
                strengths=[core_advantage],
                use_cases=[use_cases],
                limitations=limitations,
                pricing_tier=f"{stars}/5",
            )

    def _parse_tools(self) -> None:
        """Parse tools table from markdown (V2.21 P5-28 拆分: 抽 _is_tool_section_header + _is_known_tool + _build_tool_info)."""
        tool_pattern = r"\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|"
        in_tools_section = False
        for line in self.matrix_content.split("\n"):
            if _is_tool_section_header(line):
                in_tools_section = True
                continue
            if not (in_tools_section and line.startswith("|")):
                continue
            m = re.match(tool_pattern, line)
            if not m or m.group(1).startswith(" "):
                continue
            name = m.group(1).strip()
            if not _is_known_tool(name):
                continue
            self.tools[name] = _build_tool_info(name, m, line)
