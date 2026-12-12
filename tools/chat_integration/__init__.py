"""
ADG Team Chat Integration - Slack, Feishu (Lark), DingTalk.

Usage:
    from tools.chat_integration import SlackNotifier, FeishuNotifier
    slack = SlackNotifier(webhook_url)
    slack.send_report(issues, "python")

    feishu = FeishuNotifier(webhook_url)
    feishu.send_report(issues, "python")
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from tools.scripts.adg_cli import Issue

# ─────────────────────────────────────────────────────────────
# Base Notifier
# ─────────────────────────────────────────────────────────────


class BaseNotifier:
    """Base class for chat notifications."""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    def _post(self, payload: dict[str, Any]) -> bool:
        """Post payload to webhook."""
        try:
            from tools.scripts.webhook_safety import is_safe_webhook_url

            if not is_safe_webhook_url(self.webhook_url):
                return False
            data = json.dumps(payload).encode("utf-8")
            req = Request(
                self.webhook_url,
                data=data,
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=10) as resp:
                return bool(resp.status == 200)
        except Exception:  # noqa: BLE001 -- Webhook 网络发送边界，失败返 False 不中断主流程
            return False

    def send_report(
        self,
        issues: list[Issue],
        language: str,
        project: str = ".",
        title: str = "ADG Governance Report",
    ) -> bool:
        raise NotImplementedError

    def send_alert(
        self,
        message: str,
        level: str = "warning",
    ) -> bool:
        raise NotImplementedError


from tools.chat_integration._slack_notifier import SlackNotifier as SlackNotifier  # noqa: E402

# ─────────────────────────────────────────────────────────────
# Feishu (Lark)
# ─────────────────────────────────────────────────────────────


class FeishuNotifier(BaseNotifier):
    """Send governance reports to Feishu (Lark)."""

    def send_report(
        self,
        issues: list[Issue],
        language: str,
        project: str = ".",
        title: str = "ADG Governance Report",
    ) -> bool:
        error_count = sum(1 for i in issues if i.severity == "error")
        warn_count = sum(1 for i in issues if i.severity == "warning")
        info_count = sum(1 for i in issues if i.severity == "info")

        status = "🔴 FAIL" if error_count > 0 else ("🟡 WARN" if warn_count > 0 else "✅ PASS")

        # Build Feishu card
        elements = [
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**项目:** {project}\n**语言:** {language}\n**状态:** {status}",
                },
            },
            {
                "tag": "div",
                "fields": [
                    {
                        "is_short": True,
                        "text": {
                            "tag": "lark_md",
                            "content": f"**错误:** {error_count}",
                        },
                    },
                    {
                        "is_short": True,
                        "text": {
                            "tag": "lark_md",
                            "content": f"**警告:** {warn_count}",
                        },
                    },
                    {
                        "is_short": True,
                        "text": {
                            "tag": "lark_md",
                            "content": f"**信息:** {info_count}",
                        },
                    },
                    {
                        "is_short": True,
                        "text": {
                            "tag": "lark_md",
                            "content": f"**总计:** {len(issues)}",
                        },
                    },
                ],
            },
            {"tag": "hr"},
        ]

        # Add top issues
        top_issues = sorted(
            issues,
            key=lambda i: {"error": 0, "warning": 1, "info": 2}.get(i.severity, 3),
        )[:5]
        if top_issues:
            issue_lines = "\n".join([f"- `{i.rule_id}` {Path(i.file).name}:{i.line} {i.message}" for i in top_issues])
            elements.append(
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**主要问题:**\n{issue_lines}",
                    },
                }
            )

        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": f"🛡️ {title}"},
                    "template": ("red" if error_count > 0 else ("yellow" if warn_count > 0 else "green")),
                },
                "elements": elements,
            },
        }

        return self._post(payload)

    def send_alert(self, message: str, level: str = "warning") -> bool:
        template = {"error": "red", "warning": "yellow", "info": "blue"}.get(level, "orange")
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": "⚠️ ADG Alert"},
                    "template": template,
                },
                "elements": [
                    {"tag": "div", "text": {"tag": "lark_md", "content": message}},
                ],
            },
        }
        return self._post(payload)


# ─────────────────────────────────────────────────────────────
# DingTalk
# ─────────────────────────────────────────────────────────────


class DingTalkNotifier(BaseNotifier):
    """Send governance reports to DingTalk."""

    def send_report(
        self,
        issues: list[Issue],
        language: str,
        project: str = ".",
        title: str = "ADG Governance Report",
    ) -> bool:
        error_count = sum(1 for i in issues if i.severity == "error")
        warn_count = sum(1 for i in issues if i.severity == "warning")

        status = "🔴 FAIL" if error_count > 0 else ("🟡 WARN" if warn_count > 0 else "✅ PASS")
        top_issues = sorted(
            issues,
            key=lambda i: {"error": 0, "warning": 1, "info": 2}.get(i.severity, 3),
        )[:5]

        text = f"### {title}\n\n"
        text += f"**项目:** {project} | **语言:** {language} | **状态:** {status}\n\n"
        text += f"错误: {error_count} | 警告: {warn_count} | 总计: {len(issues)}\n\n"

        if top_issues:
            text += "**主要问题:**\n"
            for i in top_issues:
                text += f"- `{i.rule_id}` {Path(i.file).name}:{i.line} {i.message}\n"

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": f"ADG: {project}",
                "text": text,
            },
        }

        return self._post(payload)

    def send_alert(self, message: str, level: str = "warning") -> bool:
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": "ADG Alert",
                "text": f"### ⚠️ ADG Alert ({level})\n\n{message}",
            },
        }
        return self._post(payload)


# ─────────────────────────────────────────────────────────────
# Factory
# ─────────────────────────────────────────────────────────────


def create_notifier(webhook_url: str) -> BaseNotifier:
    """Create appropriate notifier based on webhook URL."""
    if "slack.com" in webhook_url or webhook_url.startswith("slack://"):
        url = webhook_url.replace("slack://", "https://hooks.slack.com/services/")
        return SlackNotifier(url)
    elif "feishu" in webhook_url or "larksuite" in webhook_url:
        return FeishuNotifier(webhook_url)
    elif "dingtalk" in webhook_url or "oapi.dingtalk" in webhook_url:
        return DingTalkNotifier(webhook_url)
    else:
        # Default to Slack format
        return SlackNotifier(webhook_url)
