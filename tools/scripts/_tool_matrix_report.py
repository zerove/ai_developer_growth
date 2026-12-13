"""AI Tool Matrix 报告域混入：更新报告生成（方法体逐字搬移）。

消费须从门面 ``tools.scripts.update_ai_tool_matrix`` 导入组合类；
直接导入本混入将缺其他域方法。
常量 ``MATRIX_PATH`` 在函数内经门面解析（模块级小 helper ``_matrix_path``），不在模块头绑定。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts._tool_matrix_models import ModelInfo
from tools.scripts._tool_matrix_parse import ToolInfo


def _matrix_path() -> Path:
    """经门面解析当前 MATRIX_PATH（函数内读取，兼容测试替身补丁）。"""
    import tools.scripts.update_ai_tool_matrix as _facade

    return _facade.MATRIX_PATH


class _ToolMatrixReportMixin:
    """报告域混入：generate_report/_build_*。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        tools: dict[str, ToolInfo]
        models: dict[str, ModelInfo]
        matrix_content: str

    def generate_report(self) -> str:
        """Generate a human-readable update report (V2.21 P5-27 拆分: 抽 _build_*_section)."""
        report = [
            "# AI Tool Matrix Update Report",
            f"\n**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Matrix File**: {_matrix_path()}",
            "\n---\n",
        ]

        model_updates = [m for m in self.models.values() if m.update_available]
        tool_updates = [t for t in self.tools.values() if t.update_available]

        report.extend(self._build_model_section(model_updates))
        report.extend(self._build_tool_section(tool_updates))
        report.extend(self._build_cli_versions())
        report.extend(self._build_recommendations(model_updates, tool_updates))
        report.append(f"\n---\n*Next check recommended: {(datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')}*")
        return "\n".join(report)

    def _build_model_section(self, model_updates: list[Any]) -> list[str]:
        """生成 Model Updates 段 (方法级 helper).

        Args:
            model_updates: 有 update_available 的 model 列表

        Returns:
            报告行列表
        """
        if model_updates:
            return [
                "## 📦 Model Updates Available",
                *[f"- **{m.name}**: {m.current_version} → {m.latest_version}" for m in model_updates],
            ]
        return ["## ✅ All Models Up to Date"]

    def _build_tool_section(self, tool_updates: list[Any]) -> list[str]:
        """生成 Tool Updates 段 (方法级 helper).

        Args:
            tool_updates: 有 update_available 的 tool 列表

        Returns:
            报告行列表
        """
        if tool_updates:
            return [
                "\n## 🔧 Tool Updates Available",
                *[f"- **{t.name}**: {t.current_version} → {t.latest_version}" for t in tool_updates],
            ]
        return ["\n## ✅ All Tools Up to Date"]

    def _build_cli_versions(self) -> list[str]:
        """生成 CLI Versions 段 (方法级 helper).

        Returns:
            报告行列表
        """
        lines = ["\n## 💻 Installed CLI Versions"]
        for name, tool in self.tools.items():
            if tool.current_version and tool.current_version != "latest":
                lines.append(f"- {name}: {tool.current_version}")
        return lines

    def _build_recommendations(self, model_updates: list[Any], tool_updates: list[Any]) -> list[str]:
        """生成 Recommendations 段 (方法级 helper).

        Args:
            model_updates: 有 update 的 model 列表
            tool_updates: 有 update 的 tool 列表

        Returns:
            报告行列表
        """
        lines = ["\n## 💡 Recommendations"]
        if model_updates or tool_updates:
            lines.extend(
                [
                    "1. Update the matrix file with new versions",
                    "2. Run integration tests after updates",
                    "3. Consider updating configuration files (.ai-sync.json, etc.)",
                ]
            )
        else:
            lines.append("No immediate updates required. Re-check in 1 week.")
        return lines
