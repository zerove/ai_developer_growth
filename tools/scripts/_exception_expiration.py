"""例外到期管理（exception_manager 拆分真源，见 ADR-099）。"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from datetime import datetime, timezone

from ._exception_models import ExceptionRequest, ExceptionStatus, ExpirationAlert

logger = logging.getLogger(__name__)


class ExpirationManager:
    """到期管理器"""

    def __init__(
        self,
        alert_days: list[int] | None = None,
        notification_webhook: str | None = None,
        auto_revoke: bool = True,
    ):
        self.alert_days = alert_days or [30, 14, 7, 3, 1]
        self.notification_webhook = notification_webhook
        self.auto_revoke = auto_revoke
        self._alerts: dict[str, ExpirationAlert] = {}

    def _is_eligible_for_expiration_check(self, req: ExceptionRequest) -> bool:
        """判断 req 是否可处理: 已批准 + 有 expires 字段.

        V2.18 P3-5 拆分: 从 check_expirations (C=11) 抽出.
        """
        return req.status == ExceptionStatus.APPROVED and bool(req.expires)

    def _collect_expiration_alerts(self, req: ExceptionRequest, now: datetime, alerts: list[ExpirationAlert]) -> None:
        """收集 req 的过期告警, 按 alert_days 列表匹配.

        V2.18 P3-5 拆分: 从 check_expirations (C=11) 抽出.
        V2.20 P4-27 拆分: 抽 _parse_expiry_date 收口 None + ValueError 守卫,
        _emit_single_alert 收口告警构造 + 去重 + 发送.
        告警去重: 同一 req + alert_day 只触发一次 (self._alerts 索引).
        """
        exp_date = self._parse_expiry_date(req.expires)
        if exp_date is None:
            return
        days_left = (exp_date - now).days

        for alert_day in self.alert_days:
            self._emit_single_alert(req, alert_day, days_left, alerts)

    def _parse_expiry_date(self, expires: str | None) -> datetime | None:
        """解析 expires 字符串为 datetime, 失败返 None.

        Args:
            expires: ISO 格式日期字符串 (None 时直接返 None)

        Returns:
            datetime 对象或 None
        """
        if expires is None:
            return None
        try:
            return datetime.fromisoformat(expires)
        except ValueError:
            return None

    def _emit_single_alert(
        self,
        req: ExceptionRequest,
        alert_day: int,
        days_left: int,
        alerts: list[ExpirationAlert],
    ) -> None:
        """为单个 alert_day 触发告警 (含去重 + 发送).

        Args:
            req: 例外请求
            alert_day: 告警天数阈值
            days_left: 距过期天数
            alerts: 告警列表 (in-place append)
        """
        if days_left != alert_day:
            return
        alert_id = f"{req.id}-{alert_day}d"
        if alert_id in self._alerts:
            return
        expires = req.expires
        assert expires is not None  # narrow: caller (_collect) already checked
        alert = ExpirationAlert(
            request_id=req.id,
            rule_id=req.rule_id,
            paths=req.paths,
            expires_at=expires,
            days_until_expiry=days_left,
            severity=req.requested_severity,
        )
        self._alerts[alert_id] = alert
        alerts.append(alert)
        self._send_alert(alert)

    def _auto_revoke_if_expired(self, req: ExceptionRequest, now: datetime) -> None:
        """若已过期且启用 auto_revoke, 撤销 req 状态.

        V2.18 P3-5 拆分: 从 check_expirations (C=11) 抽出.
        V2.20 P4-28 拆分: 抽 _is_revokeable 收口 4 守卫 (auto_revoke/expires/已过期/APPROVED),
        主函数仅守卫 + 副作用.
        """
        if not self._is_revokeable(req, now):
            return
        req.status = ExceptionStatus.EXPIRED
        self._notify_expired(req)

    def _is_revokeable(self, req: ExceptionRequest, now: datetime) -> bool:
        """判断 req 是否应被自动撤销 (auto_revoke 开启 + 已过期 + APPROVED).

        Args:
            req: 例外请求
            now: 当前 UTC 时间

        Returns:
            True if 应撤销
        """
        if not self.auto_revoke:
            return False
        if not req.expires:
            return False
        try:
            exp_date = datetime.fromisoformat(req.expires)
        except ValueError:
            return False
        if (exp_date - now).days >= 0:
            return False
        return req.status == ExceptionStatus.APPROVED

    def check_expirations(self, requests: list[ExceptionRequest]) -> list[ExpirationAlert]:
        """检查即将到期的例外 (orchestrator).

        V2.18 P3-5 拆分: 从 C=11 / 50 行主函数拆出 3 个 helper.
        主函数仅负责: 遍历 → 过滤 → 收集告警 → 自动撤销.
        """
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        alerts: list[ExpirationAlert] = []

        for req in requests:
            if not self._is_eligible_for_expiration_check(req):
                continue
            self._collect_expiration_alerts(req, now, alerts)
            self._auto_revoke_if_expired(req, now)

        return alerts

    def get_pending_alerts(self) -> list[ExpirationAlert]:
        return [a for a in self._alerts.values() if not a.notified]

    def mark_alert_notified(self, alert: ExpirationAlert) -> None:
        alert.notified = True
        alert.notified_at = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        self._send_alert(alert)  # 重发确认

    def _send_alert(self, alert: ExpirationAlert) -> None:
        if self.notification_webhook:
            from tools.scripts.webhook_safety import is_safe_webhook_url

            if not is_safe_webhook_url(self.notification_webhook):
                logger.warning(f"Expiration alert webhook blocked (unsafe URL): {self.notification_webhook}")
                return
            try:
                import urllib.request

                payload = json.dumps(
                    {
                        "event": "exception_expiring",
                        "data": asdict(alert),
                    }
                ).encode()
                req = urllib.request.Request(
                    self.notification_webhook,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                urllib.request.urlopen(req, timeout=5)  # nosec B310
            except Exception as e:  # noqa: BLE001 -- Webhook 网络发送为外部边界，失败只警告不中断主流程
                logger.warning(f"Expiration alert webhook failed: {e}")

    def _notify_expired(self, req: ExceptionRequest) -> None:
        if self.notification_webhook:
            from tools.scripts.webhook_safety import is_safe_webhook_url

            if not is_safe_webhook_url(self.notification_webhook):
                logger.warning(f"Expiration notification blocked (unsafe URL): {self.notification_webhook}")
                return
            try:
                import urllib.request

                payload = json.dumps(
                    {
                        "event": "exception_expired",
                        "data": req.to_dict(),
                    }
                ).encode()
                http_req = urllib.request.Request(
                    self.notification_webhook,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                urllib.request.urlopen(http_req, timeout=5)  # nosec B310
            except Exception as e:  # noqa: BLE001 -- Webhook 网络发送为外部边界，失败只警告不中断主流程
                logger.warning(f"Expiration notification failed: {e}")
