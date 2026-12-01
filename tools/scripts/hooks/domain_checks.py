"""领域检查函数: language-rules, quality-gate, governance-audit。

ADR-089: 基线、棘轮、输出格式化与 governance 构造拆到
``hooks.baseline`` / ``hooks.baseline_ratchet`` / ``hooks.quality_gate_checks`` /
``hooks.governance_audit``。本模块保留测试会 monkeypatch 的编排函数，并
re-export 历史符号，保持 ``tools.scripts.hooks.domain_checks.X`` 导入兼容。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools.scripts.ai_quality_gate import check_file
from tools.scripts.hooks.baseline import (
    _count_issues,
    _issue_key,
    _load_issue_baseline,
    _merge_issue_baseline,
    _resolve_baseline_path,
    _save_issue_baseline,
    _should_skip_baseline_write,
    prune_stale_baseline_entries,
    validate_baseline_structure,
)
from tools.scripts.hooks.baseline_ratchet import (
    _apply_baseline_ratchet,
    _filter_file_against_baseline,
    _refresh_baseline_if_clean,
)
from tools.scripts.hooks.governance_audit import (
    _build_governance_checks,
    _default_governance_checks,
    _option_governance_checks,
    _run_governance_checks,
    run_arch_graph,
    run_pr_review,
)
from tools.scripts.hooks.quality_gate_checks import (
    _SKIP_DIR_PARTS,
    _collect_checkable_files,
    _compute_output_totals,
    _determine_checks,
    _format_json_output,
    _format_output,
    _format_text_output,
    _record_run_history,
)
from tools.scripts.validate_language_rules import (
    detect_language_from_file,
    validate_directory,
    validate_file,
)

__all__ = [
    "run_arch_graph",
    "run_governance_audit",
    "run_language_rules",
    "run_pr_review",
    "run_quality_gate",
    "_SKIP_DIR_PARTS",
    "_apply_baseline_ratchet",
    "_build_governance_checks",
    "_check_index_subprocess",
    "_collect_checkable_files",
    "_compute_output_totals",
    "_count_issues",
    "_default_governance_checks",
    "_determine_checks",
    "_filter_file_against_baseline",
    "_format_json_output",
    "_format_output",
    "_format_text_output",
    "_issue_key",
    "_load_issue_baseline",
    "_merge_issue_baseline",
    "_option_governance_checks",
    "_record_run_history",
    "_refresh_baseline_if_clean",
    "_resolve_baseline_path",
    "_run_governance_checks",
    "_save_issue_baseline",
    "_should_skip_baseline_write",
    "prune_stale_baseline_entries",
    "validate_baseline_structure",
]


def run_language_rules(path: Path, lang: str | None = None, output_format: str = "text") -> tuple[bool, str]:
    """Run language-specific rules validation.

    Args:
        path: File or directory to validate.
        lang: Language override (auto-detected if None).
        output_format: text|json（json 时输出包含 meta 的结构化结果）
    """
    if path.is_file():
        language = lang or detect_language_from_file(path)
        if not language:
            return False, f"Cannot detect language for {path}"
        result = validate_file(path, language)
        if output_format == "json":
            data: dict[str, Any] = result.to_dict() if hasattr(result, "to_dict") else {"passed": result.passed}
            data["meta"] = {"files_checked": 1, "mode": "file", "format": "json"}
            return result.passed, json.dumps(data, indent=2, ensure_ascii=False)
        return result.passed, str(result.to_dict())
    else:
        results = validate_directory(path)
        passed = all(r.passed for r in results)
        total_issues = sum(len(r.issues) for r in results)
        if output_format == "json":
            payload = {
                "passed": passed,
                "path": str(path),
                "files_checked": len(results),
                "total_issues": total_issues,
                "results": [{"file": r.file, "passed": r.passed, "issues": len(r.issues)} for r in results],
                "meta": {"files_checked": len(results), "total_issues": total_issues, "mode": "directory"},
            }
            return passed, json.dumps(payload, indent=2, ensure_ascii=False)
        output = "\n".join(f"{r.file}: {'PASS' if r.passed else 'FAIL'} ({len(r.issues)} issues)" for r in results)
        return passed, output


def _run_checks_on_files(
    files: list[Path],
    checks: list[str],
) -> list[tuple[Path, dict[str, Any]]]:
    """对每个文件运行检查, 跳过无法识别语言的文件。

    测试代码 (路径含 'tests') 只做 annotation 检查。

    ADR-016 拆分: 从 run_quality_gate 抽出。
    """
    results: list[tuple[Path, dict[str, Any]]] = []
    for filepath in files:
        lang = detect_language_from_file(filepath)
        if not lang:
            continue
        file_checks = ["annotation"] if "tests" in filepath.parts else checks
        result = check_file(filepath, file_checks)
        results.append((filepath, result))
    return results


def run_quality_gate(
    path: Path,
    *,
    full: bool = False,
    check_annotation: bool = False,
    check_security: bool = False,
    check_type: bool = False,
    check_error: bool = False,
    check_structure: bool = False,
    check_patterns: bool = False,
    format: str = "text",
) -> tuple[bool, str]:
    """Run AI Quality Gate checks (orchestrator).

    ADR-016 拆分: 从 C=41 / 182 行主函数拆出 7 个 helper。
    主函数仅负责编排, 行数 < 50。
    """
    checks = _determine_checks(
        full=full,
        check_annotation=check_annotation,
        check_security=check_security,
        check_type=check_type,
        check_error=check_error,
        check_structure=check_structure,
        check_patterns=check_patterns,
    )

    filtered_files = _collect_checkable_files(path)
    if not filtered_files:
        return True, "No files to check"

    all_results = _run_checks_on_files(filtered_files, checks)
    if not all_results:
        return True, "No files to check"

    baseline_path = _resolve_baseline_path()
    original_results = list(all_results)
    existing_baseline = _load_issue_baseline(baseline_path)

    all_results, baseline_exempt, baseline_note = _apply_baseline_ratchet(all_results, baseline_path)

    passed_count = sum(1 for _, r in all_results if r["passed"])
    failed_count = len(all_results) - passed_count
    total_issues = sum(len(r["issues"]) for _, r in all_results)

    if failed_count == 0:
        _refresh_baseline_if_clean(original_results, baseline_path, existing_baseline, full)

    output = _format_output(all_results, format, baseline_exempt, baseline_note)
    _record_run_history(all_results, passed_count, failed_count, total_issues)
    return failed_count == 0, output


def _check_index_subprocess() -> bool:
    """运行 governance-docs-validator check-index 子命令 (模块级 helper).

    保留在 ``domain_checks`` 中：测试通过
    ``patch("tools.scripts.hooks.domain_checks.subprocess.run")`` 拦截本调用。

    Returns:
        True 如果 returncode == 0
    """
    validator = Path(__file__).resolve().parents[3] / ".jcode" / "scripts" / "governance-docs-validator.py"
    result = subprocess.run(
        [
            sys.executable,
            str(validator),
            "check-index",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return result.returncode == 0


def _load_governance_auditor() -> Any:
    """Dynamically load the governance auditor module."""
    spec = importlib.util.spec_from_file_location(
        "governance_auditor",
        Path(__file__).resolve().parents[3] / ".jcode" / "scripts" / "governance-auditor.py",
    )
    if spec is None or spec.loader is None:
        raise ImportError("Failed to load governance_auditor module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_governance_audit(
    *,
    full: bool = False,
    validate_docs: bool = False,
    check_ai_sdlc: bool = False,
    audit_hallucination: bool = False,
    check_index: bool = False,
) -> tuple[bool, str]:
    """Run governance audit checks.

    Args:
        full: Run all governance checks.
        validate_docs: Validate governance docs.
        check_ai_sdlc: Check AI-SDLC compliance.
        audit_hallucination: Audit hallucination risks.
        check_index: Check index references.
    """
    ga = _load_governance_auditor()

    checks = _build_governance_checks(
        ga,
        full=full,
        validate_docs=validate_docs,
        check_ai_sdlc=check_ai_sdlc,
        audit_hallucination=audit_hallucination,
        check_index=check_index,
        check_index_fn=_check_index_subprocess,
    )

    failed, output = _run_governance_checks(checks)
    return len(failed) == 0, output
