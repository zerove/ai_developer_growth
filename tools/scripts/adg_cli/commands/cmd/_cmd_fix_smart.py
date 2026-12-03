"""Smart-fix scanning helpers for ``cmd_fix`` (ADR-088 split)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts.rules_engine.models import CheckResult, Issue

if TYPE_CHECKING:
    from tools.scripts.rules_engine.models import CheckResult as CheckResultLike


def _smart_scan_ruff_issues(files: list[Path]) -> tuple[list[CheckResultLike], int]:
    """对文件列表跑 ruff check，产出 CheckResult 列表（供 create_plan）。"""
    results: list[CheckResult] = []
    scan_errors = 0
    for f in files:
        try:
            from tools.scripts._common import ruff_command

            proc = subprocess.run(
                ruff_command("check", "--output-format=concise", str(f)),
                capture_output=True,
                text=True,
                timeout=60,
            )
        except Exception as exc:  # noqa: BLE001 - 单文件扫描失败不中断整体
            print(f"Warning: ruff scan {f} failed: {exc}", file=sys.stderr)
            scan_errors += 1
            continue
        issues: list[Issue] = []
        for line in (proc.stdout or "").splitlines():
            parts = line.split(":", 4)
            if len(parts) >= 4 and parts[1].isdigit() and parts[2].isdigit():
                code = parts[3].split()[0] if parts[3].split() else "E501"
                issues.append(
                    Issue(
                        rule_id=code,
                        severity="warning",
                        category="style",
                        file=str(f),
                        line=int(parts[1]),
                        column=int(parts[2]),
                        message=parts[-1],
                        fix_hint="ruff --fix",
                    )
                )
        results.append(CheckResult(file=str(f), issues=issues, language="python"))
    return results, scan_errors
