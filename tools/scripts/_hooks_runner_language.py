"""hooks_runner 语言规则/门禁域（拆分自 hooks_runner，P2#2）。

``_run_simple``/``run_*`` 一律经门面解析，保住测试对门面符号的
替换面；函数体由 AST 段落逐字搬移，仅调用点改为经门面解析。
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts.rules_engine.models import CheckResult

if TYPE_CHECKING:
    # 类型检查期声明：门面转发的历史符号，运行期无属性（ADR-101）。
    # 签名与真源（hooks/tool_runner.py、hooks/domain_checks.py）逐字对齐。
    _run_simple: Callable[[Callable[[], tuple[bool, str]] | tuple[bool, str]], int]
    run_governance_audit: Callable[..., tuple[bool, str]]
    run_language_rules: Callable[[Path, str | None, str], tuple[bool, str]]
    run_quality_gate: Callable[..., tuple[bool, str]]

from tools.scripts._hooks_runner_resolver import _facade, _resolve_attr


def _print_check_result(result: CheckResult) -> None:
    """Print a single check result if it has issues."""
    if result.issues:
        for issue in result.issues:
            severity_icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}.get(issue.severity, "?")
            print(f"  {severity_icon} {result.file}:{issue.line} [{issue.rule_id}] {issue.message}")


def _language_rules_fix(args: argparse.Namespace) -> int:
    from tools.scripts.rules_engine.auto_fix import FAILED_WRITE_RULE_IDS, apply_fixes_to_directory, format_fix_results

    fix_results = apply_fixes_to_directory(args.path, dry_run=False)
    print(format_fix_results(fix_results))
    # ADR-072: 写盘失败/拒绝写盘必须非零退出；MANUAL FIX REQUIRED 是正常产物。
    return 1 if any(r.rule_id in FAILED_WRITE_RULE_IDS for r in fix_results) else 0


def _language_rules_cache(args: argparse.Namespace) -> int:
    from tools.scripts.app_config import get_path, get_setting
    from tools.scripts.rules_engine.checker import check_directory

    jobs: int = int(str(getattr(args, "jobs", None) or get_setting("jobs", 4)))
    db_path = getattr(args, "db", None) or str(get_path("trend_db", Path("adg_quality.db")))
    stats: dict[str, Any] = {}
    results = check_directory(args.path, jobs=jobs, use_cache=True, db_path=db_path, stats=stats)
    passed = all(r.passed for r in results)
    if getattr(args, "format", "text") == "json":
        meta: dict[str, Any] = {
            "files_checked": int(stats.get("files_checked", len(results))),
            "cache": True,
            "use_cache": bool(stats.get("use_cache", True)),
            "cache_supported": bool(stats.get("cache_supported", True)),
            "cache_engine": stats.get("cache_engine"),
            "cache_reason": stats.get("cache_reason"),
            "cache_initialized": bool(stats.get("cache_initialized", False)),
            "cache_degraded": stats.get("cache_degraded"),
            "cache_hits": stats.get("cache_hits"),
            "cache_misses": stats.get("cache_misses"),
            "cache_hit_rate": stats.get("cache_hit_rate"),
            "parallel": bool(stats.get("parallel", False)),
            "jobs": int(stats.get("jobs", jobs)),
            "db_path": db_path,
        }
        payload = {
            "passed": passed,
            "path": str(args.path),
            "files_checked": len(results),
            "results": [{"file": r.file, "passed": r.passed, "issues": len(r.issues)} for r in results],
            "meta": meta,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        lines = [f"{r.file}: {'PASS' if r.passed else 'FAIL'} ({len(r.issues)} issues)" for r in results]
        print("\n".join(lines) if lines else "No files to check")
    return 0 if passed else 1


def _handle_language_rules(args: argparse.Namespace) -> int:
    """Handle language-rules command."""
    if getattr(args, "fix", False):
        return _facade()._language_rules_fix(args)
    if getattr(args, "cache", False):
        return _facade()._language_rules_cache(args)
    return _resolve_attr("_run_simple")(
        _resolve_attr("run_language_rules")(args.path, args.lang, getattr(args, "format", "text"))
    )


def _handle_quality_gate(args: argparse.Namespace) -> int:
    """Handle quality-gate command."""
    return _resolve_attr("_run_simple")(
        _resolve_attr("run_quality_gate")(
            args.path,
            full=args.full,
            check_annotation=args.check_annotation,
            check_security=args.check_security,
            check_type=args.check_type,
            check_error=args.check_error,
            check_structure=args.check_structure,
            check_patterns=args.check_patterns,
            format=args.format,
        )
    )


def _handle_governance_audit(args: argparse.Namespace) -> int:
    """Handle governance-audit command."""
    return _resolve_attr("_run_simple")(
        _resolve_attr("run_governance_audit")(
            full=args.full,
            validate_docs=args.validate_docs,
            check_ai_sdlc=args.check_ai_sdlc,
            audit_hallucination=args.audit_hallucination,
            check_index=args.check_index,
        )
    )
