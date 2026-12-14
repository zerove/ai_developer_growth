"""sync_issues 核心域混入（拆分自 sync_issues，AST 逐字搬移）。

构造与缓存初始化原样迁入本混入类；门面组合类经多继承获得，
``__module__`` 仍为门面。门面符号经 _sync_issues_resolver._resolve_attr 解析（ADR-103 模式）。
"""

from __future__ import annotations

from github import Github
from github.Label import Label
from github.Milestone import Milestone
from github.Project import Project
from github.Repository import Repository

from tools.scripts._sync_issues_resolver import _resolve_attr


class _SyncIssuesCoreMixin:
    """GitHub Projects/Issue 同步器核心域（混入门面 GitHubProjectsSync）。"""

    github: Github
    repo: Repository
    project: Project
    token: str
    repo_name: str
    project_number: int
    _labels_cache: dict[str, Label]
    _milestones_cache: dict[str, Milestone]
    _project_columns_cache: dict[str, str]

    def __init__(self, token: str, repo: str, project_number: int):
        self.github = _resolve_attr("Github")(token)
        self.repo = self.github.get_repo(repo)
        self.project = self.github.get_project(project_number)
        self.token = token
        self.repo_name = repo
        self.project_number = project_number

        # 缓存
        self._labels_cache: dict[str, Label] = {}
        self._milestones_cache: dict[str, Milestone] = {}
        self._project_columns_cache: dict[str, str] = {}  # column_name -> column_id

        self._init_caches()

    def _init_caches(self) -> None:
        """初始化缓存"""
        # 缓存标签
        for label in self.repo.get_labels():
            self._labels_cache[label.name.lower()] = label

        # 缓存里程碑
        for milestone in self.repo.get_milestones(state="all"):
            self._milestones_cache[milestone.title.lower()] = milestone

        # 缓存项目列
        if hasattr(self.project, "get_columns"):
            for column in self.project.get_columns():
                self._project_columns_cache[column.name] = str(column.id)
