"""sync_issues 批量与查询域混入（拆分自 sync_issues，AST 逐字搬移）。

全量同步、指定同步与查询原样迁入本混入类；门面组合类经多继承获得，
``__module__`` 仍为门面。门面符号经 _sync_issues_resolver._resolve_attr 解析（ADR-103 模式）。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from github.Issue import Issue
from github.Project import Project
from github.Repository import Repository

if TYPE_CHECKING:
    from tools.scripts.sync_issues import ProjectCard


class _SyncIssuesBulkMixin:
    """批量与查询域（混入门面 GitHubProjectsSync）。"""

    repo: Repository
    repo_name: str
    project_number: int
    project: Project
    _project_columns_cache: dict[str, str]

    if TYPE_CHECKING:

        def _get_project_cards(self) -> list[ProjectCard]: ...

        def sync_issue_to_project(self, issue_number: int) -> dict[str, Any]: ...

        def sync_project_to_issues(self) -> list[dict[str, Any]]: ...

    # ==================== 工具方法 ====================

    def full_sync(self, dry_run: bool = False) -> dict[str, Any]:
        """全量同步：双向同步所有 Issue 和 Project 卡片"""
        print(f"开始全量同步: {self.repo_name} -> Project #{self.project_number}")

        results: dict[str, Any] = {
            "issues_to_project": [],
            "project_to_issues": [],
            "errors": [],
        }

        # 1. 将所有开放 Issue 同步到 Project
        open_issues = list(self.repo.get_issues(state="open"))
        print(f"发现 {len(open_issues)} 个开放 Issue")

        for issue in self.repo.get_issues(state="all"):
            try:
                if not dry_run:
                    result = self.sync_issue_to_project(issue.number)
                    results["issues_to_project"].append({"issue": issue.number, "result": result})
            except Exception as e:  # noqa: BLE001 -- GitHub API 逐 Issue 同步为外部边界，失败记入 results.errors 继续
                results["errors"].append({"issue": issue.number, "error": str(e)})

        # 2. 从 Project 同步回 Issue
        project_results = self.sync_project_to_issues()
        results["project_to_issues"] = project_results

        return results

    def sync_specific_issues(self, issue_numbers: list[int]) -> dict[str, Any]:
        """同步指定的 Issue 列表"""
        results = []
        for num in issue_numbers:
            try:
                result = self.sync_issue_to_project(num)
                results.append({"issue": num, "result": "success", "detail": result})
            except Exception as e:  # noqa: BLE001 -- GitHub API 逐 Issue 同步为外部边界，失败记入 results 继续
                results.append({"issue": num, "result": "error", "error": str(e)})
        return {"results": results}

    def get_project_info(self) -> dict[str, Any]:
        """获取 Project 信息"""
        return {
            "id": self.project.id,
            "name": self.project.name,
            "number": self.project.number,
            "columns": list(self._project_columns_cache.keys()),
            "columns_count": len(self._project_columns_cache),
        }

    @staticmethod
    def _extract_issue_number(card: object) -> int | None:
        """从 card.content_url 提取 issue number, 不含 '/issues/' 返 None.

        V2.19 P3-41 拆分: 从 list_project_issues (B=7) 抽出.
        """
        content_url = getattr(card, "content_url", None)
        if not content_url or "/issues/" not in content_url:
            return None
        return int(content_url.split("/issues/")[-1])

    @staticmethod
    def _build_issue_summary(issue: Issue, card: object) -> dict[str, Any]:
        """构造 issue summary dict (number/title/state/labels/assignees/column).

        V2.19 P3-41 拆分: 从 list_project_issues (B=7) 抽出.
        """
        return {
            "number": issue.number,
            "title": issue.title,
            "state": issue.state,
            "labels": [label.name for label in issue.labels],
            "assignees": [assignee.login for assignee in issue.assignees],
            "column": (card.column_name if hasattr(card, "column_name") else "Unknown"),
        }

    def list_project_issues(self) -> list[dict[str, Any]]:
        """列出 Project 中的所有 Issue (orchestrator).

        V2.19 P3-41 拆分: 从 B=7 / 20 行方法拆出 2 个 helper.
        主方法仅负责: 委托 _extract_issue_number → 获取 issue → 委托 _build_issue_summary.
        """
        cards = self._get_project_cards()
        issues: list[dict[str, Any]] = []
        for card in cards:
            issue_num = self._extract_issue_number(card)
            if issue_num is None:
                continue
            issue = self.repo.get_issue(issue_num)
            issues.append(self._build_issue_summary(issue, card))
        return issues
