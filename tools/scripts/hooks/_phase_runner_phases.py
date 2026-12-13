"""phase_runner 阶段调度域（ADR-128 拆分真源）。

phase 别名、拓扑排序、并行/串行/full 编排；阶段函数经门面解析保 patch 面。
函数体逐字迁移自原 phase_runner（_run_full 状态赋值改写本状态子模块，签名不变）。
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, cast

from tools.scripts.hooks._phase_runner_resolver import _resolve_attr
from tools.scripts.hooks._phase_runner_state import _full_path
from tools.scripts.hooks.tool_runner import _detect_project_languages, _parse_languages
from tools.scripts.language_registry import Language


def _resolve_alias(name: str) -> Callable[..., Any]:
    """延迟解析 hooks_runner 的别名函数（保持测试可 patch 主模块符号）。"""
    from tools.scripts import hooks_runner

    func: Callable[..., Any] = getattr(hooks_runner, name)
    return func


def _run_lint_phase() -> tuple[bool, str]:
    result: tuple[bool, str] = _resolve_alias("run_lint")()
    return result


def _run_format_phase() -> tuple[bool, str]:
    result: tuple[bool, str] = _resolve_alias("run_format_check")()
    return result


def _run_typecheck_phase() -> tuple[bool, str]:
    result: tuple[bool, str] = _resolve_alias("run_typecheck")()
    return result


def _run_test_phase() -> tuple[bool, str]:
    result: tuple[bool, str] = _resolve_alias("run_tests")()
    return result


def _run_security_phase() -> tuple[bool, str]:
    result: tuple[bool, str] = _resolve_alias("run_security")()
    return result


def _run_quality_gate_full() -> tuple[bool, str]:
    """全量质量门禁检查（经 hooks_runner 延迟解析，保持测试可 patch）。"""

    func = _resolve_alias("run_quality_gate")
    result: tuple[bool, str] = func(_full_path, full=True)
    return result


def _run_governance_audit_full() -> tuple[bool, str]:
    """全量治理审计（经 hooks_runner 延迟解析，保持测试可 patch）。"""
    func = _resolve_alias("run_governance_audit")
    result: tuple[bool, str] = func(full=True)
    return result


def _resolve_phase_func(func_name: str) -> Callable[[], tuple[bool, str]]:
    """运行时解析阶段函数：门面属性优先（patch 面），否则本模块全局。"""
    import sys

    facade = sys.modules.get("tools.scripts.hooks.phase_runner")
    resolved = getattr(facade, func_name, None) if facade is not None else None
    if not callable(resolved):
        resolved = globals().get(func_name, None)
    if not callable(resolved):
        raise NameError(f"阶段函数未定义: {func_name}")
    return cast(Callable[[], tuple[bool, str]], resolved)


def _load_phase_tables() -> tuple[list[tuple[str, str, bool, list[str]]], dict[str, tuple[str, bool, list[str]]]]:
    """延迟加载阶段表（保持 hooks_runner 主模块对测试的可 mock 性）。"""
    from tools.scripts import hooks_runner

    return hooks_runner._CHECK_PHASES, hooks_runner._PHASE_INDEX


def _run_phase(phase_name: str, results: dict[str, tuple[bool, str]]) -> None:
    """执行单个阶段并记录结果（跳过已执行阶段）。"""
    if phase_name in results:
        return
    _, phase_index = _load_phase_tables()
    func_name, parallel, _ = phase_index[phase_name]
    _ = parallel  # 依赖解析阶段由 _run_full 统一调度并行
    print(f"⏳ [hooks] 阶段开始: {phase_name}", flush=True)
    start = time.monotonic()
    try:
        passed, output = _resolve_phase_func(func_name)()
    except Exception as e:  # noqa: BLE001 -- 阶段函数为动态分发边界，失败转 (False, str) 记录
        passed, output = False, str(e)
    elapsed = time.monotonic() - start
    status = "✅" if passed else "❌"
    print(f"{status} [hooks] 阶段完成: {phase_name} ({elapsed:.1f}s)", flush=True)
    results[phase_name] = (passed, output)


def _resolve_order() -> list[str]:
    """拓扑排序所有阶段，保证依赖先于使用者执行。"""
    order: list[str] = []
    visited: set[str] = set()

    def visit(name: str) -> None:
        if name in visited:
            return
        visited.add(name)
        _, _, deps = phase_index[name]
        for dep in deps:
            if dep in phase_index:
                visit(dep)
        order.append(name)

    _, phase_index = _load_phase_tables()
    for name in phase_index:
        visit(name)
    return order


def _run_parallel_checks() -> dict[str, tuple[bool, str]]:
    """Run parallel phase checks: lint, format, typecheck."""
    check_phases, _ = _load_phase_tables()
    parallel_phases = [name for name, _, parallel, _ in check_phases if parallel]
    results: dict[str, tuple[bool, str]] = {}
    with ThreadPoolExecutor(max_workers=len(parallel_phases)) as executor:
        futures = {
            executor.submit(_resolve_phase_func(func_name)): name
            for name, func_name, parallel, _ in check_phases
            if name in parallel_phases and parallel
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                passed, output = future.result()
            except Exception as e:  # noqa: BLE001 -- 并行阶段 future 为外部边界，失败转 (False, str) 记录
                passed, output = False, str(e)
            status = "✅" if passed else "❌"
            print(f"{status} [hooks] 并行阶段完成: {name}", flush=True)
            results[name] = (passed, output)
    return results


def _print_results_in_order(results: dict[str, tuple[bool, str]], order: list[str]) -> bool:
    """Print results in fixed order. Returns all_passed."""
    all_passed = True
    for i, name in enumerate(order, 1):
        print(f"\n📋 {i}/{len(order)}: {name}")
        passed, output = results[name]
        print(output)
        if not passed:
            all_passed = False
    return all_passed


def _run_sequential_phases(results: dict[str, tuple[bool, str]]) -> None:
    """执行串行阶段 (含依赖解析: 依赖失败则跳过)。"""
    check_phases, phase_index = _load_phase_tables()
    sequential_phases = [name for name, _, parallel, _ in check_phases if not parallel]
    for name in sequential_phases:
        _, _, deps = phase_index[name]
        passed_deps = True
        failed_deps: list[str] = []
        for dep in deps:
            if dep not in results:
                _resolve_attr("_run_phase")(dep, results)
            if not results[dep][0]:
                passed_deps = False
                failed_deps.append(dep)
        if passed_deps:
            _resolve_attr("_run_phase")(name, results)
        else:
            results[name] = (False, f"Skipped: dependency '{failed_deps}' failed")


def _run_full(args: argparse.Namespace) -> int:
    """Run the full check suite with parallel + sequential phases."""
    import tools.scripts.hooks._phase_runner_state as _state

    _state._full_args = args
    _state._full_path = args.path
    _state.sync_state()

    # 检测语言
    _state._full_langs = _parse_languages(args.lang) if args.lang else _detect_project_languages(args.path)

    if not _state._full_langs:
        print("⚠️  未检测到支持的语言，默认使用 Python")
        _state._full_langs = [Language.PYTHON]

    print("=" * 60)
    print("  FULL HOOKS RUNNER - 完整检查套件 (多语言)")
    print(f"  检测语言: {', '.join(lang.value for lang in _state._full_langs)}")
    print(f"  项目路径: {_state._full_path}")
    print("=" * 60)

    results: dict[str, tuple[bool, str]] = {}
    results.update(_resolve_attr("_run_parallel_checks")())
    _resolve_attr("_run_sequential_phases")(results)

    order = _resolve_attr("_resolve_order")()
    all_passed = _resolve_attr("_print_results_in_order")(results, order)

    print("\n" + "=" * 60)
    print("✅ ALL CHECKS PASSED" if all_passed else "❌ SOME CHECKS FAILED")
    print("=" * 60)

    return 0 if all_passed else 1
