"""sync_issues Project 到 Issue 域混入（拆分自 sync_issues，AST 逐字搬移）。

卡片状态回写 Issue 原样迁入本混入类；门面组合类经多继承获得，
``__module__`` 仍为门面。门面符号经 _sync_issues_resolver._resolve_attr 解析（ADR-103 模式）。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from github.Issue import Issue
from github.Repository import Repository

if TYPE_CHECKING:
    from tools.scripts.sync_issues import ProjectCard


class _SyncIssuesFromProjectMixin:
    """Project 到 Issue 同步域（混入门面 GitHubProjectsSync）。"""

    repo: Repository
    _project_columns_cache: dict[str, str]

    if TYPE_CHECKING:

        def _get_project_cards(self) -> list[ProjectCard]: ...

    def sync_project_to_issues(self) -> list[dict[str, Any]]:
        """从 Project 同步卡片状态回 Issue"""
        results = []
        project_cards = self._get_project_cards()

        for card in project_cards:
            if not card.content_url or "/issues/" not in card.content_url:
                continue

            issue_number = int(card.content_url.split("/issues/")[-1])
            issue = self.repo.get_issue(int(issue_number))

            # 根据列名更新 Issue 状态/标签
            result = self._sync_card_to_issue(issue, card.column_id, card.note)
            results.append({"issue": issue.number, "result": result})

        return results

    @staticmethod
    def _resolve_column_name(columns_cache: dict[str, str], column_id: str) -> str:
        """由列 ID 反查列名.

        V2.18 P3-14 拆分: 从 _sync_card_to_issue (C=11) 抽出.
        返回空串表示找不到.
        """
        for name, cid in columns_cache.items():
            if cid == column_id:
                return name
        return ""

    @staticmethod
    def _sync_label(issue: Issue, column_name: str) -> str | None:
        """根据列名追加标签 (若未存在).

        V2.18 P3-14 拆分: 从 _sync_card_to_issue (C=11) 抽出.
        返回变更描述或 None (无需变更).
        """
        column_to_label = {
            "Ready": "ready",
            "In Progress": "in-progress",
            "In Review": "in-review",
            "Blocked": "blocked",
            "Done": "done",
        }
        if column_name not in column_to_label:
            return None
        label_name = column_to_label[column_name]
        if any(label.name.lower() == label_name.lower() for label in issue.labels):
            return None
        issue.add_to_labels(label_name)
        return f"added label: {label_name}"

    @staticmethod
    def _sync_state(issue: Issue, column_name: str) -> str | None:
        """根据列名更新 issue 状态 (open/closed).

        V2.18 P3-14 拆分: 从 _sync_card_to_issue (C=11) 抽出.
        返回变更描述或 None (无需变更).
        """
        column_to_state = {
            "Done": "closed",
            "Todo": "open",
            "Backlog": "open",
        }
        if column_name not in column_to_state:
            return None
        target_state = column_to_state[column_name]
        if issue.state == target_state:
            return None
        issue.edit(state=target_state)
        return f"state changed to: {target_state}"

    def _sync_card_to_issue(self, issue: Issue, column_id: str, note: str | None = None) -> dict[str, Any]:
        """将卡片状态同步回 Issue (orchestrator).

        V2.18 P3-14 拆分: 从 C=11 / 63 行方法拆出 3 个 helper.
        主方法仅负责: 解析列名 → 委托 label/state → 汇总.
        """
        del note  # 暂未使用, 保留接口签名
        column_name = self._resolve_column_name(self._project_columns_cache, column_id)
        if not column_name:
            return {"status": "unknown_column"}

        changes: list[str] = []
        label_change = self._sync_label(issue, column_name)
        if label_change is not None:
            changes.append(label_change)
        state_change = self._sync_state(issue, column_name)
        if state_change is not None:
            changes.append(state_change)

        return {"status": "synced", "changes": changes}
