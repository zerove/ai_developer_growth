"""audit_to_pr CLI 构建辅助。"""

from __future__ import annotations

import sys


def _build_audit_cmd(full: bool) -> list[str]:
    """构造 governance-audit 子进程命令.

    V2.19 P3-37 拆分: 从 run_governance_audit (B=6) 抽出.
    """
    cmd = [
        sys.executable,
        "tools/scripts/hooks_runner.py",
        "governance-audit",
        "--full" if full else "",
    ]
    return [c for c in cmd if c]
