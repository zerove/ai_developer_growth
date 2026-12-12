"""增强例外管理器组合层（exception_manager 拆分真源，见 ADR-099）。"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ._exception_approval import ApprovalWorkflow
from ._exception_expiration import ExpirationManager
from ._exception_gitops import GitOpsSync
from ._exception_models import (
    ApprovalAction,
    ExceptionRequest,
    ExceptionStatus,
    ExpirationAlert,
)

logger = logging.getLogger(__name__)


class EnhancedExceptionManager:
    """增强版例外管理器 - 整合审批流、到期管理、GitOps"""

    def __init__(
        self,
        config_path: Path | None = None,
        gitops: GitOpsSync | None = None,
        approval_workflow: ApprovalWorkflow | None = None,
        expiration_manager: ExpirationManager | None = None,
    ):
        self.config_path = config_path or Path(".jcode/governance.yaml")
        self.gitops = gitops
        self.approval = approval_workflow or ApprovalWorkflow()
        self.expiration = expiration_manager or ExpirationManager()
        self._requests: dict[str, ExceptionRequest] = {}

        # Share requests with approval workflow
        self.approval._requests = self._requests

        # 从配置加载
        self._load_from_config()

        # 从 GitOps 同步
        if self.gitops:
            self._sync_from_gitops()

    def _load_from_config(self) -> None:
        """从配置文件加载例外.

        V2.20 P4-13 拆分: 抽 _load_yaml_exceptions 收口 yaml 读取 + 遍历,
        _parse_exception_entry 收口 status 转换 + from_dict.
        主函数仅负责 try/except 包裹.
        """
        try:
            self._load_yaml_exceptions()
        except Exception as e:  # noqa: BLE001 -- 配置文件 YAML 加载包装层，失败记警告后继续
            logger.warning(f"Failed to load exceptions from config: {e}")

    def _load_yaml_exceptions(self) -> None:
        """从 YAML 配置文件读取 exceptions 列表, 解析并存储.

        V2.20 P4-32 拆分: 抽 _read_exceptions_yaml 收口 yaml 读取 + 守卫,
        _import_exceptions_dict 收口遍历 + 存储.
        主函数仅 2 段委托.
        """
        data = self._read_exceptions_yaml()
        if data is None:
            return
        entries = data.get("exceptions", [])
        if isinstance(entries, list):
            self._import_exceptions_dict(entries)

    def _read_exceptions_yaml(self) -> dict[str, object] | None:
        """读取 YAML 配置文件并解析为 dict (None if 文件不存在或解析失败).

        Returns:
            解析后的 dict 或 None
        """
        if not self.config_path.exists():
            return None
        import yaml

        with open(self.config_path) as f:
            data = yaml.safe_load(f)
        if not data or "exceptions" not in data:
            return None
        return data

    def _import_exceptions_dict(self, entries: list[dict[str, object]]) -> None:
        """导入 exceptions 列表, 解析并存储到 self._requests.

        Args:
            entries: exception entry 列表
        """
        for exc in entries:
            req = self._parse_exception_entry(exc)
            if req is not None:
                self._requests[req.id] = req

    def _parse_exception_entry(self, exc: dict[str, object]) -> ExceptionRequest | None:
        """解析单条 exception entry (status 转换 + from_dict).

        Args:
            exc: exception dict

        Returns:
            ExceptionRequest 对象, 解析失败返 None
        """
        if "status" in exc and isinstance(exc["status"], str):
            exc["status"] = ExceptionStatus(exc["status"])
        return ExceptionRequest.from_dict(exc)

    def _sync_from_gitops(self) -> None:
        """从 GitOps 同步"""
        if not self.gitops:
            return
        try:
            git_requests = self.gitops.sync_from_git()
            for req in git_requests:
                if req.id not in self._requests:
                    self._requests[req.id] = req
        except Exception as e:  # noqa: BLE001 -- GitOps 同步为可选外部边界，失败记警告不中断
            logger.warning(f"GitOps sync failed: {e}")

    def request_exception(
        self,
        rule_id: str,
        paths: list[str],
        reason: str,
        severity: str,
        requested_severity: str,
        expires: str | None,
        created_by: str,
        reviewers: list[str] | None = None,
    ) -> ExceptionRequest:
        """申请例外"""
        req = self.approval.create_request(
            rule_id=rule_id,
            paths=paths,
            reason=reason,
            severity=severity,
            requested_severity=requested_severity,
            expires=expires,
            created_by=created_by,
            reviewers=reviewers,
        )
        self._requests[req.id] = req

        # 自动批准检查
        self.approval.auto_approve_if_owner(req)

        # 保存配置
        self.save_config()

        # 同步到 GitOps
        self._sync_to_gitops()

        return req

    def approve_exception(self, request_id: str, reviewer: str, comment: str = "") -> bool:
        """批准例外"""
        result = self.approval.review_request(request_id, ApprovalAction.APPROVE, reviewer, comment)
        if result:
            self.save_config()
            self._sync_to_gitops()
        return result

    def reject_exception(self, request_id: str, reviewer: str, comment: str = "") -> bool:
        """拒绝例外"""
        result = self.approval.review_request(request_id, ApprovalAction.REJECT, reviewer, comment)
        if result:
            self.save_config()
            self._sync_to_gitops()
        return not result  # 返回 True 表示操作成功（拒绝了）

    def revoke_exception(self, request_id: str) -> bool:
        """撤销例外"""
        req = self._requests.get(request_id)
        if not req:
            return False
        req.status = ExceptionStatus.REVOKED
        self.save_config()
        self._sync_to_gitops()
        return True

    def check_expirations(self) -> list[ExpirationAlert]:
        """检查到期情况"""
        return self.expiration.check_expirations(list(self._requests.values()))

    def get_active_exceptions(self) -> list[ExceptionRequest]:
        """获取当前有效的例外.

        V2.20 P4-16 拆分: 抽 _is_active_request 收口 APPROVED 守卫 + 过期检查,
        主函数仅负责遍历 + 收集.
        """
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        active: list[ExceptionRequest] = []
        for req in self._requests.values():
            if self._is_active_request(req, now):
                active.append(req)
        return active

    def _is_active_request(self, req: ExceptionRequest, now: datetime) -> bool:
        """判断 req 是否当前有效 (APPROVED + 未过期).

        Args:
            req: 例外请求
            now: 当前 UTC 时间

        Returns:
            True if APPROVED 且未过期, 否则 False
        """
        if req.status != ExceptionStatus.APPROVED:
            return False
        if not req.expires:
            return True
        try:
            if datetime.fromisoformat(req.expires) < now:
                req.status = ExceptionStatus.EXPIRED
                return False
        except ValueError:
            pass
        return True

    def get_all_requests(self) -> list[ExceptionRequest]:
        return list(self._requests.values())

    def get_request(self, request_id: str) -> ExceptionRequest | None:
        return self._requests.get(request_id)

    def save_config(self) -> None:
        """保存配置文件"""
        try:
            import yaml

            data = {
                "version": 1,
                "updated_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
                "exceptions": [{**req.to_dict(), "status": req.status.value} for req in self._requests.values()],
            }
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w") as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
        except Exception as e:  # noqa: BLE001 -- 配置文件 YAML 保存边界，失败记日志
            logger.error(f"Failed to save config: {e}")

    def _sync_to_gitops(self) -> None:
        if self.gitops:
            self.gitops.sync_to_git(list(self._requests.values()))

    def generate_audit_report(self) -> dict[str, Any]:
        """生成审计报告.

        V2.20 P4-14 拆分: 抽 _build_status_breakdown 收口 by_status 统计,
        _build_requests_summary 收口 requests + approval_history 列表.
        主函数仅负责 metadata + 3 段委托.
        """
        return {
            "generated_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
            "total_requests": len(self._requests),
            "by_status": self._build_status_breakdown(),
            "pending_review": self._count_pending(),
            "expiring_soon": len(self.expiration.get_pending_alerts()),
            "requests": [r.to_dict() for r in self._requests.values()],
            "approval_history": [r.to_dict() for r in self.approval._approval_records],
        }

    def _build_status_breakdown(self) -> dict[str, int]:
        """按 status 分组统计 request 数量.

        Returns:
            {status_value: count}
        """
        return {
            status.value: sum(1 for r in self._requests.values() if r.status == status) for status in ExceptionStatus
        }

    def _count_pending(self) -> int:
        """统计 PENDING 状态 request 数量.

        Returns:
            PENDING 状态计数
        """
        return sum(1 for r in self._requests.values() if r.status == ExceptionStatus.PENDING)
