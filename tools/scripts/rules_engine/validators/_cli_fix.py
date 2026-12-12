"""自动修复与阈值检查域（自 cli.py 拆分，函数体逐字搬移）。"""

from __future__ import annotations

from pathlib import Path

from .models import FixResult, ValidationResult


def _apply_auto_fix(results: list[ValidationResult], dry_run: bool) -> int:
    """Apply auto-fixes. Returns 0 on success, 1 if dry-run with no results.

    ``dry_run`` 的语义**只是"不要写盘"**，不得夹带"提前退出"的副作用。
    该函数过去把两个无关语义耦合在同一个参数上（见 ``_handle_auto_fix``
    的历史 ``return -1`` 早退信号），导致调用方一旦为"禁止写盘"而把
    ``dry_run`` 置 True，就会连带激活"跳过后续输出阶段"。
    """
    from tools.scripts.fix_applier import apply_fixes

    all_fixes: list[FixResult] = []
    for result in results:
        fp = Path(result.file)
        fixes = apply_fixes(fp, result.issues, dry_run=dry_run)
        all_fixes.extend(fixes)

    if all_fixes:
        action = "Would fix" if dry_run else "Fixed"
        print(f"\n{action} {len(all_fixes)} issue(s):")
        for fix in all_fixes:
            print(f"  {fix.file}:{fix.line} [{fix.rule_id}]")
            print(f"    - {fix.original}")
            print(f"    + {fix.fixed}")

    if dry_run and not results:
        # 注意: 此处的 -1 只是一个**历史遗留的"提前退出"信号**, 不是
        # "无结果"的表达。它让 _handle_auto_fix 返回 0, 而 main 把
        # "非 None" 一律当作"该退出了" —— 于是**任何** dry_run 且无结果的
        # 调用都会吞掉后面的 json / health-score / 文本输出。
        #
        # 该信号与本次修复的 gating 直接冲突: 不传 --fix 也必须走 dry_run,
        # 若保留它, "不写盘"就会意外变成 "提前退出"。
        #
        # 无结果时无需修任何东西, 也无需提前退出 —— 返回 0 交回控制权,
        # 让 main 继续走输出阶段。保留 -1 的唯一历史价值是"没有可看的文件
        # 就别刷屏", 但那属于输出策略, 不该由 auto-fix 阶段越权决定。
        return 0
    return 0


def _check_thresholds(
    results: list[ValidationResult],
    max_errors: int | None,
    max_warnings: int | None,
    fail_on_warnings: bool,
) -> int | None:
    """Check threshold constraints. Returns 1 for failure, None for pass."""
    if max_errors is not None:
        total_errors = sum(r.error_count for r in results)
        if total_errors > max_errors:
            print(f"\nFAILED: {total_errors} errors exceeds max-errors={max_errors}")
            return 1

    if max_warnings is not None:
        total_warnings = sum(r.warning_count for r in results)
        if total_warnings > max_warnings:
            print(f"\nFAILED: {total_warnings} warnings exceeds max-warnings={max_warnings}")
            return 1

    if fail_on_warnings and any(r.warning_count > 0 for r in results):
        return 1

    return None
