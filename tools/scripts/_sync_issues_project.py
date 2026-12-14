"""sync_issues Issue 到 Project 域混入（拆分自 sync_issues，AST 逐字搬移）。

单 Issue 同步与列解析原样迁入本混入类；门面组合类经多继承获得，
``__module__`` 仍为门面。门面符号经 _sync_issues_resolver._resolve_attr 解析（ADR-103 模式）。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import requests
from github.Issue import Issue
from github.Project import Project
from github.Repository import Repository

from tools.scripts._sync_issues_resolver import _resolve_attr

if TYPE_CHECKING:
    from tools.scripts.sync_issues import ProjectCard


class _SyncIssuesProjectMixin:
    """Issue 到 Project 同步域（混入门面 GitHubProjectsSync）。"""

    repo: Repository
    project: Project
    token: str
    _project_columns_cache: dict[str, str]

    # ==================== 同步核心逻辑 ====================

    def sync_issue_to_project(self, issue_number: int) -> dict[str, Any]:
        """将单个 Issue 同步到 Project"""
        issue = self.repo.get_issue(issue_number)

        # 检查是否已在 Project 中
        project_cards = self._get_project_cards()
        existing_card = None
        for card in project_cards:
            if card.content_url and f"/issues/{issue_number}" in card.content_url:
                existing_card = card
                break

        if existing_card:
            # 更新现有卡片
            return self._update_project_card(existing_card, issue)
        else:
            # 创建新卡片
            return self._create_project_card(issue)

    def _get_project_cards(self) -> list[ProjectCard]:
        """获取 Project 中所有卡片 (转换为结构化协议对象)"""
        cards: list[ProjectCard] = []
        if hasattr(self.project, "get_columns"):
            for column in self.project.get_columns():
                for card in column.get_cards():
                    cards.append(
                        _resolve_attr("_SimpleCard")(
                            id=card.id,
                            column_id=str(getattr(card, "column_id", "")),
                            content_url=getattr(card, "content_url", None),
                            note=getattr(card, "note", None),
                        )
                    )
        return cards

    def _create_project_card(self, issue: Issue) -> dict[str, Any]:
        """在 Project 中创建卡片"""
        # 确定目标列（默认第一列或按标签/状态映射）
        column_id = self._get_target_column_id(issue)

        # 使用 GitHub REST API 创建卡片
        url = f"https://api.github.com/projects/columns/{column_id}/cards"
        headers = {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github.v3+json",
        }
        data: dict[str, Any] = {"content_type": "Issue", "content_id": issue.id}

        response = requests.post(url, headers=headers, json=data, timeout=10)
        if response.status_code == 201:
            return {"status": "created", "card": response.json()}
        else:
            return {"status": "error", "error": response.text}

    def _update_project_card(self, card: ProjectCard, issue: Issue) -> dict[str, Any]:
        """更新 Project 卡片（移动到正确的列）"""
        target_column_id = self._get_target_column_id(issue)

        if card.column_id == target_column_id:
            return {"status": "up_to_date"}

        # 移动卡片
        url = f"https://api.github.com/projects/columns/cards/{card.id}/moves"
        headers = {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github.v3+json",
        }
        data = {"position": "top", "column_id": target_column_id}

        response = requests.post(url, headers=headers, json=data, timeout=10)
        if response.status_code == 201:
            return {"status": "moved", "card": response.json()}
        else:
            return {"status": "error", "error": response.text}

    @staticmethod
    def _find_column_for_labels(
        issue: Issue,
        label_mapping: dict[str, str],
        columns_cache: dict[str, str],
    ) -> str:
        """检查 issue 标签, 返回首个匹配的列 ID (无则空串).

        V2.19 P3-40 拆分: 从 _get_target_column_id (B=7) 抽出.
        """
        for label in issue.labels:
            key = label.name.lower()
            if key in label_mapping:
                column_name = label_mapping[key]
                if column_name in columns_cache:
                    return columns_cache[column_name]
        return ""

    @staticmethod
    def _find_column_for_state(
        issue: Issue,
        state_mapping: dict[str, str],
        columns_cache: dict[str, str],
    ) -> str:
        """根据 issue.state 查列 ID (无则空串).

        V2.19 P3-40 拆分: 从 _get_target_column_id (B=7) 抽出.
        """
        state = issue.state.lower()
        if state in state_mapping:
            column_name = state_mapping[state]
            if column_name in columns_cache:
                return columns_cache[column_name]
        return ""

    @staticmethod
    def _default_column_id(columns_cache: dict[str, str]) -> str:
        """返回 columns_cache 第一个列 ID, 空 cache 返空串.

        V2.19 P3-40 拆分: 从 _get_target_column_id (B=7) 抽出.
        """
        columns = list(columns_cache.values())
        return columns[0] if columns else ""

    def _get_target_column_id(self, issue: Issue) -> str:
        """根据 Issue 状态/标签确定目标列 (orchestrator).

        V2.19 P3-40 拆分: 从 B=7 / 35 行方法拆出 3 个 helper + 提升 2 个映射常量.
        主方法仅负责: 3 段委托 (label → state → default).
        """
        # 状态映射
        state_mapping = {
            "open": "Todo",
            "closed": "Done",
        }

        # 标签映射优先
        label_mapping = {
            "ready": "Ready",
            "in-progress": "In Progress",
            "in-review": "In Review",
            "blocked": "Blocked",
            "done": "Done",
        }

        label_match = self._find_column_for_labels(issue, label_mapping, self._project_columns_cache)
        if label_match:
            return label_match

        state_match = self._find_column_for_state(issue, state_mapping, self._project_columns_cache)
        if state_match:
            return state_match

        return self._default_column_id(self._project_columns_cache)
