"""audit_to_pr 审计输出解析辅助。"""

from __future__ import annotations


def _parse_failed_summary_line(line: str) -> list[str] | None:
    """解析 'Failed checks: a, b, c' 行.

    V2.18 P3-7 拆分: 从 parse_audit_output (C=11) 抽出.
    返回失败检查名列表, 不匹配返回 None.
    """
    if "Failed checks:" not in line:
        return None
    return [c.strip() for c in line.replace("Failed checks:", "").split(",") if c.strip()]
