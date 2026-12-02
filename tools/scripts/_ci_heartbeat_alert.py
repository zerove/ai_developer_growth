"""CI 心跳告警文案。"""

from __future__ import annotations

from datetime import datetime, timezone

from ._ci_heartbeat_models import HealthVerdict

ALERT_TITLE_PREFIX = "CI 心跳: 门禁失效"


def _alert_title(workflow: str) -> str:
    """按工作流生成唯一告警标题，使不同工作流的告警互不干扰。"""
    return f"{ALERT_TITLE_PREFIX} ({workflow})"


def _issue_body(verdict: HealthVerdict, workflow: str, recovered: bool) -> str:
    """构造告警 Issue 正文；带检测时间戳，便于判断是否为陈旧告警。"""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    state = "已恢复" if recovered else "仍失效"
    lines = [
        "由 `make ci-alert` 自动维护，请勿手工关闭。",
        "",
        f"- 状态：**{state}**",
        f"- 工作流：`{workflow}`",
        f"- 结论：{verdict.reason}",
        f"- 检测时间：{stamp}",
    ]
    if verdict.detail:
        lines.append(f"- 详情：{verdict.detail}")
    if verdict.run_id:
        lines.append(f"- 相关 run：#{verdict.run_id}")
    lines += [
        "",
        "排查顺序：",
        "1. `make ci-heartbeat` 复现并查看详情",
        "2. 若提示配额耗尽，检查账户 Actions 用量：https://github.com/settings/billing",
        "3. 若提示工作流问题，运行 actionlint 检查 `.github/workflows/`",
        "",
        "背景见 ADR-057：检测器必须在 CI 之外运行，配额耗尽时 CI 内的检测器会一并死亡。",
    ]
    return "\n".join(lines)
