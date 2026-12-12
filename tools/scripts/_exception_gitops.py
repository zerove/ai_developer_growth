"""例外 GitOps 同步（exception_manager 拆分真源，见 ADR-099）。"""

from __future__ import annotations

import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ._exception_models import ExceptionRequest, ExceptionStatus

logger = logging.getLogger(__name__)


class GitOpsSync:
    """GitOps 同步器 - 双向同步例外规则到 Git 仓库"""

    def __init__(
        self,
        repo_path: Path,
        exceptions_file: str = ".jcode/exceptions.yaml",
        branch: str = "main",
        remote: str = "origin",
        auto_commit: bool = True,
        auto_push: bool = False,
    ):
        self.repo_path = repo_path
        self.exceptions_file = repo_path / exceptions_file
        self.branch = branch
        self.remote = remote
        self.auto_commit = auto_commit
        self.auto_push = auto_push

    def sync_to_git(self, requests: list[ExceptionRequest]) -> bool:
        """将例外同步到 Git 仓库"""
        try:
            # 确保目录存在
            self.exceptions_file.parent.mkdir(parents=True, exist_ok=True)

            # 生成 YAML 内容
            import yaml

            data: dict[str, Any] = {
                "version": 1,
                "updated_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
                "exceptions": [
                    {**req.to_dict(), "status": req.status.value}
                    for req in requests
                    if req.status == ExceptionStatus.APPROVED
                ],
            }

            # 写入文件
            with open(self.exceptions_file, "w") as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)

            # Git 提交
            if self.auto_commit:
                exception_count = len(data["exceptions"])
                self._git_commit(f"chore: sync exceptions ({exception_count} rules)")

            return True
        except Exception as e:  # noqa: BLE001 -- GitOps 提交含文件写与 git 命令，属外部边界，失败记日志并返回 False
            logger.error(f"GitOps sync to git failed: {e}")
            return False

    def sync_from_git(self) -> list[ExceptionRequest]:
        """从 Git 仓库同步例外.

        V2.20 P4-15 拆分: 抽 _load_git_yaml_exceptions 收口 yaml 读取 + 遍历,
        _parse_git_exception 收口 status 转换 + from_dict + 强制 APPROVED.
        主函数仅负责 try/except 包裹.
        """
        try:
            return self._load_git_yaml_exceptions()
        except Exception as e:  # noqa: BLE001 -- GitOps 同步包装层：内部加载已收窄，失败记日志并返回空列表
            logger.error(f"GitOps sync from git failed: {e}")
            return []

    def _load_git_yaml_exceptions(self) -> list[ExceptionRequest]:
        """从 Git YAML 文件读取 exceptions, 解析为 Request 列表."""
        if not self.exceptions_file.exists():
            return []
        import yaml

        with open(self.exceptions_file) as f:
            data = yaml.safe_load(f)

        if not data or "exceptions" not in data:
            return []

        return [self._parse_git_exception(exc) for exc in data["exceptions"]]

    def _parse_git_exception(self, exc_data: dict[str, object]) -> ExceptionRequest:
        """解析单条 Git exception (status 转换 + 强制 APPROVED + from_dict).

        Args:
            exc_data: exception dict

        Returns:
            ExceptionRequest 对象 (status=APPROVED)
        """
        if "status" in exc_data and isinstance(exc_data["status"], str):
            exc_data["status"] = ExceptionStatus(exc_data["status"])
        req = ExceptionRequest.from_dict(exc_data)
        req.status = ExceptionStatus.APPROVED  # Git 中的默认为已批准
        return req

    def pull_latest(self) -> bool:
        """拉取最新代码"""
        try:
            subprocess.run(
                ["git", "pull", self.remote, self.branch],
                cwd=self.repo_path,
                check=True,
                capture_output=True,
                timeout=60,
            )
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Git pull failed: {e.stderr.decode()}")
            return False

    def _git_commit(self, message: str) -> None:
        """Git 提交"""
        try:
            subprocess.run(
                ["git", "add", str(self.exceptions_file.relative_to(self.repo_path))],
                cwd=self.repo_path,
                check=True,
                capture_output=True,
                timeout=10,
            )
            subprocess.run(
                ["git", "commit", "-m", message],
                cwd=self.repo_path,
                check=True,
                capture_output=True,
                timeout=10,
            )
            if self.auto_push:
                subprocess.run(
                    ["git", "push", self.remote, self.branch],
                    cwd=self.repo_path,
                    check=True,
                    capture_output=True,
                    timeout=60,
                )
        except subprocess.CalledProcessError as e:
            logger.error(f"Git commit failed: {e.stderr.decode()}")
