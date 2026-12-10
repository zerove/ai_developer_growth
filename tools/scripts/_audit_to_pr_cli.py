"""audit_to_pr CLI 构建辅助。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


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


def _build_audit_to_pr_parser() -> argparse.ArgumentParser:
    """构造 CLI 参数解析器.

    V2.19 P3-39 拆分: 从 main (B=6) 抽出.
    """
    parser = argparse.ArgumentParser(description="治理审计到 PR 报告生成器")
    parser.add_argument("--run-audit", action="store_true", help="运行完整治理审计")
    parser.add_argument("--create-pr", action="store_true", help="创建 GitHub PR (需配合 --run-audit)")
    parser.add_argument("--output", type=Path, help="输出报告到文件")
    parser.add_argument("--stdin", action="store_true", help="从 stdin 读取 JSON 数据 (旧版本兼容)")
    parser.add_argument("--title", default="chore: governance audit report", help="PR 标题")
    parser.add_argument("--base", default="main", help="PR 基础分支")
    parser.add_argument("--no-full", action="store_true", help="运行快速审计 (不含 security/test)")
    return parser
