"""secret_scanner 的纯辅助函数。"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.scripts.secret_scanner import SecretFinding, SecretScanner


def _count_scanned_files(path: Path, scan_workspace: bool) -> int:
    """统计扫描文件数 (模块级 helper, Phase 33b-6 fix, ADR-047).

    仅在 scan_workspace=True 时统计 (其他模式 git-history/pr-diff 涉及 git 状态).
    path 是文件 → 1. path 是目录 → glob 计数 (排除 .git/子目录).
    """
    if not scan_workspace:
        return 0
    if path.is_file():
        return 1
    if path.is_dir():
        return sum(1 for p in path.rglob("*") if p.is_file() and ".git" not in p.parts)
    return 0


def _deduplicate_findings(findings: list[SecretFinding]) -> list[SecretFinding]:
    """按 (tool, rule_id, file, line) 4 元组去重 (模块级 helper).

    Args:
        findings: 候选 findings 列表

    Returns:
        去重后 findings 列表
    """
    seen: set[tuple[str, str, str, int]] = set()
    unique: list[SecretFinding] = []
    for f in findings:
        key = (f.tool, f.rule_id, f.file, f.line)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def _run_tool(
    scanner: SecretScanner,
    tool: str,
    path: Path,
    scan_types: list[str],
    all_findings: list[SecretFinding],
    tools_used: list[str],
    errors: list[str],
) -> None:
    """执行单 tool 扫描 (模块级 helper, in-place 修改 3 列表).

    Args:
        scanner: SecretScanner 实例
        tool: 工具名 (gitleaks/trufflehog/detect-secrets)
        path: 扫描路径
        scan_types: 扫描类型列表
        all_findings: 累积 findings (in-place)
        tools_used: 工具名累积 (in-place)
        errors: 错误累积 (in-place)
    """
    tool_runners = {
        "gitleaks": scanner._run_gitleaks,
        "trufflehog": scanner._run_trufflehog,
    }
    if tool in tool_runners:
        tools_used.append(tool)
        runner = tool_runners[tool]
        for st in scan_types:
            try:
                findings = runner(path, st)
                all_findings.extend(findings)
            except Exception as e:  # noqa: BLE001 -- 扫描工具 runner 为外部子进程边界，失败记入 errors 继续
                errors.append(f"{tool} {st}: {e}")
    elif tool == "detect-secrets":
        tools_used.append(tool)
        try:
            findings = scanner._run_detect_secrets(path, "workspace")
            all_findings.extend(findings)
        except Exception as e:  # noqa: BLE001 -- detect-secrets 外部工具边界，失败记入 errors 继续
            errors.append(f"detect-secrets: {e}")
