"""扫描器组合域真源（ADR-103 模式拆分）：SecretScanner 工厂、scan 调度与便捷函数。

SecretScanResult/SecretScanner 构造点经门面解析（_secret_scanner_resolver
._resolve_attr），注解用显式导入；SecretScanner 由门面组合类继承本类与
_secret_scanner_tools 混入，完整方法见门面。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, cast

from tools.scripts._secret_scanner_finding import SecretFinding
from tools.scripts._secret_scanner_helpers import _count_scanned_files, _deduplicate_findings, _run_tool
from tools.scripts._secret_scanner_resolver import _resolve_attr
from tools.scripts._secret_scanner_result import SecretScanResult
from tools.scripts._secret_scanner_tools import _SecretScannerToolsMixin

if TYPE_CHECKING:
    from tools.scripts.secret_scanner import SecretScanner


class _SecretScannerCoreMixin(_SecretScannerToolsMixin):
    """秘钥扫描器"""

    tools: list[str]
    allowlist: list[str]

    def __init__(
        self,
        tools: list[str] | None = None,
        allowlist: list[str] | None = None,
        verify_active: bool = False,
        entropy_threshold: float = 4.5,
    ):
        self.tools = tools or ["gitleaks", "trufflehog"]
        self.allowlist = allowlist or []
        self.verify_active = verify_active
        self.entropy_threshold = entropy_threshold

    def scan(
        self,
        path: Path,
        scan_workspace: bool = True,
        scan_git_history: bool = True,
        scan_pr_diff: bool = False,
    ) -> SecretScanResult:
        """执行扫描

        V2.21 P5-2 拆分: 抽 _run_tool 收口单 tool × scan_types 调度,
        _deduplicate_findings 收口 4 元组去重 for,
        主函数仅 scan_types 构造 + 调度 + 去重 + 组装.
        """
        import time

        start = time.time()

        all_findings: list[SecretFinding] = []
        tools_used: list[str] = []
        errors: list[str] = []

        scan_types = self._build_scan_types(scan_workspace, scan_git_history, scan_pr_diff)

        for tool in self.tools:
            _run_tool(cast("SecretScanner", self), tool, path, scan_types, all_findings, tools_used, errors)

        unique_findings = _deduplicate_findings(all_findings)
        scanned_files = _count_scanned_files(path, scan_workspace)

        return _resolve_attr("SecretScanResult")(
            findings=unique_findings,
            scanned_files=scanned_files,
            scan_duration_ms=int((time.time() - start) * 1000),
            tools_used=tools_used,
            errors=errors,
        )

    def _build_scan_types(self, scan_workspace: bool, scan_git_history: bool, scan_pr_diff: bool) -> list[str]:
        """构造 scan_types 列表 (实例级 helper).

        Args:
            scan_workspace: 是否扫描 workspace
            scan_git_history: 是否扫描 git 历史
            scan_pr_diff: 是否扫描 PR diff

        Returns:
            scan_types 列表
        """
        scan_types: list[str] = []
        if scan_workspace:
            scan_types.append("workspace")
        if scan_git_history:
            scan_types.append("git-history")
        if scan_pr_diff:
            scan_types.append("pr-diff")
        return scan_types


def scan_secrets(
    path: Path,
    tools: list[str] | None = None,
    allowlist: list[str] | None = None,
    scan_workspace: bool = True,
    scan_git_history: bool = True,
    scan_pr_diff: bool = False,
    verify_active: bool = False,
    entropy_threshold: float = 4.5,
    output_format: str = "text",
    output_file: Path | None = None,
) -> SecretScanResult:
    """便捷函数: 执行秘钥扫描"""
    scanner = _resolve_attr("SecretScanner")(
        tools=tools,
        allowlist=allowlist,
        verify_active=verify_active,
        entropy_threshold=entropy_threshold,
    )

    result = scanner.scan(
        path,
        scan_workspace=scan_workspace,
        scan_git_history=scan_git_history,
        scan_pr_diff=scan_pr_diff,
    )

    # 输出
    if output_format == "sarif" and output_file:
        output_file.write_text(json.dumps(result.to_sarif(), indent=2))
    elif output_format == "json" and output_file:
        output_file.write_text(result.to_json())

    return result


__all__ = ["_SecretScannerCoreMixin", "scan_secrets"]
