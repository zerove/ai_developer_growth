"""AI Tool Matrix 更新写入域混入：矩阵落盘与日期刷新（方法体逐字搬移）。

消费须从门面 ``tools.scripts.update_ai_tool_matrix`` 导入组合类；
直接导入本混入将缺其他域方法。
常量 ``MATRIX_PATH`` 在函数内经门面解析当前属性，不在模块头绑定。
本模块自持 ``logger``。
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import TYPE_CHECKING

from tools.scripts._tool_matrix_models import ModelInfo
from tools.scripts._tool_matrix_parse import ToolInfo

logger = logging.getLogger(__name__)


class _ToolMatrixUpdateMixin:
    """更新写入域混入：update_matrix/_process_*_updates/_apply_*_update。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        tools: dict[str, ToolInfo]
        models: dict[str, ModelInfo]
        matrix_content: str

    def update_matrix(self) -> bool:
        """Update the markdown matrix with new versions."""
        if not self.models and not self.tools:
            return False

        changed = self._process_model_updates() or self._process_tool_updates()

        if changed:
            import tools.scripts.update_ai_tool_matrix as _facade

            matrix_path = _facade.MATRIX_PATH
            backup_path = matrix_path.with_suffix(".md.backup")
            backup_path.write_text(self.matrix_content, encoding="utf-8")
            logger.info(f"Backup created: {backup_path}")

            matrix_path.write_text(self.matrix_content, encoding="utf-8")
            logger.info(f"Matrix updated: {matrix_path}")

        return changed

    def _process_model_updates(self) -> bool:
        """处理所有模型更新, 返回是否有变更."""
        changed = False
        for model_name, model in self.models.items():
            if model.update_available and model.latest_version:
                changed = self._apply_model_update(self.matrix_content, model_name, model) or changed
        return changed

    def _process_tool_updates(self) -> bool:
        """处理所有工具更新, 返回是否有变更."""
        changed = False
        for tool_name, tool in self.tools.items():
            if tool.update_available and tool.latest_version:
                changed = self._apply_tool_update(self.matrix_content, tool_name, tool) or changed
        return changed

    def _apply_model_update(self, content: str, model_name: str, model: ModelInfo) -> bool:
        """应用单个模型的版本更新到 markdown (模块级 helper).

        矩阵表体无版本列: 有可用更新时刷新矩阵元数据日期
        (frontmatter `updated:` + 头部 `**更新日期**` 行), 使 `--update` 真正落盘.
        无匹配元数据时返回 False, 不产生内容变更.

        Args:
            content: 当前矩阵内容
            model_name: 模型名
            model: 模型信息

        Returns:
            是否发生了内容变更
        """
        if not (model.update_available and model.latest_version):
            return False
        today = datetime.now().strftime("%Y-%m-%d")
        new_content = re.sub(r"(?m)^updated:.*$", f"updated: {today}", content)
        new_content = re.sub(
            r"> \*\*更新日期\*\*: \d{4}-\d{2}-\d{2}",
            f"> **更新日期**: {today}",
            new_content,
        )
        if new_content != self.matrix_content:
            self.matrix_content = new_content
            return True
        return False

    def _apply_tool_update(self, content: str, tool_name: str, tool: ToolInfo) -> bool:
        """应用单个工具的版本更新到 markdown (模块级 helper).

        与模型一致: 有可用更新时刷新矩阵元数据日期.

        Args:
            content: 当前矩阵内容
            tool_name: 工具名
            tool: 工具信息

        Returns:
            是否发生了内容变更
        """
        if not (tool.update_available and tool.latest_version):
            return False
        today = datetime.now().strftime("%Y-%m-%d")
        new_content = re.sub(r"(?m)^updated:.*$", f"updated: {today}", content)
        new_content = re.sub(
            r"> \*\*更新日期\*\*: \d{4}-\d{2}-\d{2}",
            f"> **更新日期**: {today}",
            new_content,
        )
        if new_content != self.matrix_content:
            self.matrix_content = new_content
            return True
        return False
