"""audit_to_pr 结果格式化辅助。"""

from __future__ import annotations

import subprocess
from typing import Any


def _format_audit_result(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    """格式化 audit subprocess 成功结果.

    V2.19 P3-37 拆分: 从 run_governance_audit (B=6) 抽出.
    """
    return {
        "success": result.returncode == 0,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode,
    }


def _format_audit_error(stderr: str, returncode: int = -1) -> dict[str, Any]:
    """格式化 audit subprocess 失败结果.

    V2.19 P3-37 拆分: 从 run_governance_audit (B=6) 抽出.
    """
    return {
        "success": False,
        "stdout": "",
        "stderr": stderr,
        "returncode": returncode,
    }
