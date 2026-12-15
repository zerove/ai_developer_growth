"""质量基线棘轮：存量豁免与只紧不松刷新（从 domain_checks 拆出，ADR-089）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts.hooks.baseline import (
    _apply_file_line_exclusion,
    _issue_key,
    _load_issue_baseline,
    _merge_issue_baseline,
    _save_issue_baseline,
    _should_skip_baseline_write,
    prune_stale_baseline_entries,
)
from tools.scripts.rules_engine.logger import logger


def _filter_file_against_baseline(
    r: dict[str, Any],
    base_counts: dict[str, int],
) -> tuple[dict[str, Any], int]:
    """单个文件的 issues 基线豁免过滤 (Phase 36c cc 拆分: 从 _apply_baseline_ratchet 抽出).

    Returns:
        (过滤后的新 result, 该文件豁免数量)
    """
    cur_counts: dict[str, int] = {}
    kept_issues: list[dict[str, Any]] = []
    exempt = 0
    for issue in r["issues"]:
        key = _issue_key(issue)
        cur_counts[key] = cur_counts.get(key, 0) + 1
        if cur_counts[key] <= base_counts.get(key, 0):
            exempt += 1
            continue
        kept_issues.append(issue)
    new_r = {**r, "issues": kept_issues}
    if kept_issues:
        new_r["passed"] = False
    elif not r["passed"] and r["issues"]:
        new_r["passed"] = True
    return new_r, exempt


def _apply_baseline_ratchet(
    all_results: list[tuple[Path, dict[str, Any]]],
    baseline_path: Path,
) -> tuple[list[tuple[Path, dict[str, Any]]], int, str]:
    """应用基线棘轮: 存量问题豁免，只拦截新增问题。

    Returns:
        - 过滤后的 results
        - 豁免数量
        - 备注信息

    ADR-016 拆分: 从 run_quality_gate 抽出。
    """
    filtered_results: list[tuple[Path, dict[str, Any]]] = list(all_results)
    existing_baseline = _load_issue_baseline(baseline_path)
    baseline_exempt = 0
    baseline_note = ""
    if existing_baseline is None:
        if _should_skip_baseline_write(baseline_path):
            # CI 里不改写被跟踪的基线: 门禁是**检查**, 改写会让 pre-commit
            # 报 "files were modified by this hook" → 作业假失败。
            baseline_note = f"CI 模式：跳过创建质量基线（{baseline_path}），基线由 baseline recompute 维护"
            return filtered_results, baseline_exempt, baseline_note
        _save_issue_baseline(baseline_path, all_results)
        baseline_note = f"首次运行，已创建质量基线（本次按严格模式判定）: {baseline_path}"
        return filtered_results, baseline_exempt, baseline_note
    # 文件行数排除必须在基线为空时也生效：空基线（0 存量）下若直接原样返回，
    # 排除路径的超限文件行数问题会绕过过滤误判失败（本地与 CI 同现，
    # 此前被 `if not existing_baseline: return` 短路）。故先统一应用排除，
    # 再在非空时走棘轮过滤；空基线时排除后结果即最终结果（不新建基线文件）。
    excluded_results = [(fp, _apply_file_line_exclusion(fp, r)) for fp, r in all_results]
    if not existing_baseline:
        return excluded_results, baseline_exempt, baseline_note
    filtered_results = excluded_results
    for idx, (filepath, r) in enumerate(excluded_results):
        base_counts = existing_baseline.get(str(filepath), {})
        new_r, exempt = _filter_file_against_baseline(r, base_counts)
        baseline_exempt += exempt
        filtered_results[idx] = (filepath, new_r)
    if baseline_exempt:
        baseline_note = f"基线豁免存量问题 {baseline_exempt} 个"
    return filtered_results, baseline_exempt, baseline_note


def _refresh_baseline_if_clean(
    original_results: list[tuple[Path, dict[str, Any]]],
    baseline_path: Path,
    existing_baseline: dict[str, Any] | None,
    full: bool,
) -> None:
    """无新增问题时合并刷新基线 (棘轮只紧不松)。

    ADR-016 拆分: 从 run_quality_gate 抽出。
    """
    if existing_baseline is None:
        return
    if _should_skip_baseline_write(baseline_path):
        # 同上: CI 只校验被跟踪的基线, 不刷新（刷新是 baseline recompute 职责）。
        logger.info("CI 模式：跳过质量基线刷新（基线由 baseline recompute 显式维护）")
        return
    try:
        _merge_issue_baseline(baseline_path, original_results, existing_baseline)
        if full:
            pruned = prune_stale_baseline_entries(baseline_path)
            if pruned:
                logger.info(f"质量基线清理失效条目 {pruned} 个")
    except Exception as e:  # noqa: BLE001 - 刷新失败不影响本次结果
        logger.warning(f"质量基线刷新失败: {e}")
