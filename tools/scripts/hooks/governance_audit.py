"""governance-audit 检查构造与执行（从 domain_checks 拆出，ADR-089）。"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable


class _GovernanceAuditor(Protocol):
    """governance-auditor 模块的结构化接口（动态加载，避免裸 Any 注解）。

    仅声明 domain_checks 实际调用的成员；governance-auditor.py 通过
    spec.loader.exec_module 注入，运行时仍为动态模块。
    """

    def lint(self) -> bool: ...
    def format_check(self) -> bool: ...
    def typecheck(self) -> bool: ...
    def test(self) -> bool: ...
    def validate_governance_docs(self) -> bool: ...
    def check_ai_sdlc_compliance(self) -> bool: ...
    def audit_hallucination_risks(self) -> bool: ...


def _option_governance_checks(
    ga: _GovernanceAuditor,
    *,
    full: bool,
    validate_docs: bool,
    check_ai_sdlc: bool,
    audit_hallucination: bool,
    check_index: bool,
    check_index_fn: Callable[[], bool],
) -> list[tuple[str, Callable[[], bool]]]:
    """按显式选项构造检查项 (Phase 36c cc 拆分: 从 _build_governance_checks 抽出).

    ``check_index_fn`` 由调用方注入：``_check_index_subprocess`` 定义在
    ``domain_checks``，使测试对 ``domain_checks.subprocess`` 的 monkeypatch 继续生效。
    """
    checks: list[tuple[str, Callable[[], bool]]] = []
    if full or validate_docs:
        checks.append(("Governance Docs", ga.validate_governance_docs))
    if full or check_ai_sdlc:
        checks.append(("AI-SDLC Compliance", ga.check_ai_sdlc_compliance))
    if full or audit_hallucination:
        checks.append(("Hallucination Risk", ga.audit_hallucination_risks))
    if check_index:
        checks.append(("Index References", check_index_fn))
    return checks


def _default_governance_checks(ga: _GovernanceAuditor) -> list[tuple[str, Callable[[], bool]]]:
    """无显式选项时的默认 6 项检查 (Phase 36c cc 拆分: 从 _build_governance_checks 抽出)."""
    return [
        ("Lint", ga.lint),
        ("Format", ga.format_check),
        ("Type Check", ga.typecheck),
        ("Test", ga.test),
        ("Governance Docs", ga.validate_governance_docs),
        ("AI-SDLC Compliance", ga.check_ai_sdlc_compliance),
    ]


def _build_governance_checks(
    ga: _GovernanceAuditor,
    *,
    full: bool,
    validate_docs: bool,
    check_ai_sdlc: bool,
    audit_hallucination: bool,
    check_index: bool,
    check_index_fn: Callable[[], bool],
) -> list[tuple[str, Callable[[], bool]]]:
    """构造 governance 检查列表 (优先级: 显式选项 > full > 默认 6 项, 模块级 helper).

    Args:
        ga: governance_auditor 模块
        full: 是否全量
        validate_docs: 是否校验 governance docs
        check_ai_sdlc: 是否校验 AI-SDLC
        audit_hallucination: 是否审计幻觉
        check_index: 是否校验索引
        check_index_fn: 索引校验回调（由 domain_checks 注入）

    Returns:
        [(name, func), ...] 列表
    """
    checks = _option_governance_checks(
        ga,
        full=full,
        validate_docs=validate_docs,
        check_ai_sdlc=check_ai_sdlc,
        audit_hallucination=audit_hallucination,
        check_index=check_index,
        check_index_fn=check_index_fn,
    )
    if full:
        checks = [
            ("Lint", ga.lint),
            ("Format", ga.format_check),
            ("Type Check", ga.typecheck),
            ("Test", ga.test),
            *checks,
        ]

    if not checks:
        checks = _default_governance_checks(ga)
    return checks


def _run_governance_checks(
    checks: list[tuple[str, Callable[[], bool]]],
) -> tuple[list[str], str]:
    """执行 governance 检查 + 收集结果 (模块级 helper).

    Args:
        checks: [(name, func), ...] 列表

    Returns:
        (failed_names, output) 元组
    """
    failed: list[str] = []
    output_lines: list[str] = []

    for name, func in checks:
        passed = func()
        status = "✅ PASS" if passed else "❌ FAIL"
        output_lines.append(f"  {status}: {name}")
        if not passed:
            failed.append(name)

    output = "\n".join(output_lines)
    if failed:
        output += f"\n\nFailed checks: {', '.join(failed)}"
    return failed, output


def run_pr_review() -> tuple[bool, str]:
    """Run automated AI PR review."""
    from tools.scripts.ai_pr_reviewer import (
        format_review_report,
        get_git_diff,
        review_diff,
    )

    diff = get_git_diff()
    res = review_diff(diff)
    report = format_review_report(res)
    return res["total_findings"] == 0, report


def run_arch_graph() -> tuple[bool, str]:
    """Run architecture dependency graph generation."""
    from tools.scripts.arch_visualizer import (
        generate_mermaid_diagram,
        scan_python_imports,
    )

    graph = scan_python_imports(Path("tools/scripts"))
    mermaid = generate_mermaid_diagram(graph)
    return (
        True,
        f"Architecture graph generated successfully ({len(graph)} modules mapped).\n\n```mermaid\n{mermaid}\n```",
    )
