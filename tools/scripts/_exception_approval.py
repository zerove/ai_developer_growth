"""例外审批工作流（exception_manager 拆分真源，见 ADR-099）。"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from ._exception_models import ApprovalAction, ApprovalRecord, ExceptionRequest, ExceptionStatus

logger = logging.getLogger(__name__)


class ApprovalWorkflow:
    """例外审批工作流"""

    def __init__(
        self,
        required_approvals: int = 1,
        auto_approve_owners: list[str] | None = None,
        notification_webhook: str | None = None,
    ):
        self.required_approvals = required_approvals
        self.auto_approve_owners = auto_approve_owners or []
        self.notification_webhook = notification_webhook
        self._requests: dict[str, ExceptionRequest] = {}
        self._approval_records: list[ApprovalRecord] = []

    def create_request(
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
        """创建例外申请"""
        req = ExceptionRequest(
            id=str(uuid.uuid4())[:8],
            rule_id=rule_id,
            paths=paths,
            reason=reason,
            severity=severity,
            requested_severity=requested_severity,
            expires=expires,
            created_by=created_by,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
            reviewers=reviewers or [],
        )
        self._requests[req.id] = req
        self._notify_request_created(req)
        return req

    def review_request(
        self,
        request_id: str,
        action: ApprovalAction,
        reviewer: str,
        comment: str = "",
    ) -> bool:
        """审核例外申请"""
        req = self._requests.get(request_id)
        if not req:
            raise ValueError(f"Request not found: {request_id}")

        if req.status != ExceptionStatus.PENDING:
            raise ValueError(f"Request already {req.status.value}")

        record = ApprovalRecord(
            request_id=request_id,
            action=action,
            reviewer=reviewer,
            comment=comment,
        )
        self._approval_records.append(record)

        if action == ApprovalAction.APPROVE:
            req.status = ExceptionStatus.APPROVED
            req.approved_by = reviewer
            req.approved_at = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
            self._notify_request_approved(req)
        elif action == ApprovalAction.REJECT:
            req.status = ExceptionStatus.REJECTED
            req.rejection_reason = comment
            self._notify_request_rejected(req, comment)

        return req.status == ExceptionStatus.APPROVED

    def auto_approve_if_owner(self, req: ExceptionRequest) -> bool:
        """如果是代码所有者自动批准"""
        if req.created_by in self.auto_approve_owners:
            return self.review_request(req.id, ApprovalAction.APPROVE, req.created_by, "Auto-approved by owner")
        return False

    def get_request(self, request_id: str) -> ExceptionRequest | None:
        return self._requests.get(request_id)

    def list_requests(self, status: ExceptionStatus | None = None) -> list[ExceptionRequest]:
        requests = list(self._requests.values())
        if status:
            requests = [r for r in requests if r.status == status]
        return sorted(requests, key=lambda r: r.created_at, reverse=True)

    def get_approval_history(self, request_id: str) -> list[ApprovalRecord]:
        return [r for r in self._approval_records if r.request_id == request_id]

    def _notify_request_created(self, req: ExceptionRequest) -> None:
        if self.notification_webhook:
            self._send_webhook("exception_created", req.to_dict())

    def _notify_request_approved(self, req: ExceptionRequest) -> None:
        if self.notification_webhook:
            self._send_webhook("exception_approved", req.to_dict())

    def _notify_request_rejected(self, req: ExceptionRequest, reason: str) -> None:
        if self.notification_webhook:
            self._send_webhook("exception_rejected", {**req.to_dict(), "rejection_reason": reason})

    def _send_webhook(self, event: str, data: dict[str, Any]) -> None:
        """发送 Webhook 通知 (异步)"""
        webhook_url = self.notification_webhook
        if not webhook_url:
            return
        from tools.scripts.webhook_safety import is_safe_webhook_url

        if not is_safe_webhook_url(webhook_url):
            logger.warning(f"Webhook notification blocked (unsafe URL): {webhook_url}")
            return

        def _send() -> None:
            try:
                import urllib.request

                payload = json.dumps({"event": event, "data": data}).encode()
                req = urllib.request.Request(
                    webhook_url,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                urllib.request.urlopen(req, timeout=5)  # nosec B310
            except Exception as e:  # noqa: BLE001 -- Webhook 网络发送为外部边界，失败只警告不中断主流程
                logger.warning(f"Webhook notification failed: {e}")

        threading.Thread(target=_send, daemon=True).start()
