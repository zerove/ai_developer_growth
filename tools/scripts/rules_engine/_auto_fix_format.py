"""Auto-fix result formatting helpers."""

from __future__ import annotations

from .models import FixResult


def format_fix_results(results: list[FixResult], *, format: str = "text") -> str:
    """Format fix results for display (V2.21 P5-49 拆分: 抽 _format_text + _summarize)."""
    if format == "json":
        import json

        return json.dumps([r.to_dict() for r in results], indent=2, ensure_ascii=False)

    if not results:
        return "No fixes applied."

    lines = _format_text(results)
    lines.append(_summarize(results))
    return "\n".join(lines)


def _format_text(results: list[FixResult]) -> list[str]:
    """格式化文本输出 (按 file 分组, 模块级 helper).

    Args:
        results: FixResult 列表

    Returns:
        文本行列表
    """
    lines: list[str] = []
    files = sorted(set(r.file for r in results))
    for filepath in files:
        file_results = [r for r in results if r.file == filepath]
        lines.append(f"\n📄 {filepath}")
        for r in file_results:
            status = "🔧" if r.fixed != "[MANUAL FIX REQUIRED]" else "⚠️"
            lines.append(f"  {status} Line {r.line}: [{r.rule_id}] {r.description}")
            lines.append(f"     Original: {r.original[:80]}")
            lines.append(f"     Fixed:    {r.fixed[:80]}")
    return lines


def _summarize(results: list[FixResult]) -> str:
    """汇总 fix 结果 (模块级 helper).

    Args:
        results: FixResult 列表

    Returns:
        汇总字符串
    """
    total = len(results)
    auto_fixed = sum(1 for r in results if r.fixed != "[MANUAL FIX REQUIRED]")
    manual_needed = total - auto_fixed
    return f"\nSummary: {total} issues found, {auto_fixed} auto-fixed, {manual_needed} manual fixes needed"
