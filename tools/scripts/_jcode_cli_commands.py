"""Command implementations for jcode_cli."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from tools.scripts._jcode_cli_discovery import get_project_root


def cmd_ai_native_workflow(args: argparse.Namespace) -> int:
    """Run the full AI-Native workflow pipeline."""
    from tools.scripts.jcode_ai_native_workflow import JCodeAINativeWorkflow

    workflow = JCodeAINativeWorkflow()
    intent = args.intent or "Feature Delivery via AI-Native SDLC"
    success = workflow.run_full_pipeline(intent)
    return 0 if success else 1


def cmd_ai_quality_gate(args: argparse.Namespace) -> int:
    """Run AI quality gate checks."""
    from tools.scripts.rules_engine import check_directory

    path = Path(args.path) if args.path else get_project_root()
    results = check_directory(path)

    # Print summary
    total_issues = sum(len(r.issues) for r in results)
    print("\n📊 AI Quality Gate Results:")
    print(f"  Files checked: {len(results)}")
    print(f"  Total issues: {total_issues}")

    if args.verbose:
        for result in results:
            if result.issues:
                print(f"\n{result.file}:")
                for issue in result.issues:
                    print(f"  Line {issue.line}: [{issue.severity}] {issue.message}")

    return 1 if total_issues > 0 else 0


def cmd_ai_pr_review(args: argparse.Namespace) -> int:
    """Run AI PR review on current changes."""
    from tools.scripts.ai_pr_reviewer import get_git_diff, review_diff

    diff = get_git_diff()
    if not diff:
        print("No changes to review.")
        return 0

    result = review_diff(diff)
    findings = result.get("findings", [])

    if findings:
        print(f"\n🔍 AI PR Review Found {len(findings)} Issues:")
        for finding in findings:
            print(f"  [{finding['category']}] {finding['rule']}: {finding['description']}")
        return 1
    else:
        print("✅ No issues found in PR review.")
        return 0


def cmd_case_quality(args: argparse.Namespace) -> int:
    """Analyze case study quality."""
    from tools.scripts.analyze_case_quality import (
        CaseStudyQualityAnalyzer,
        format_report,
    )

    analyzer = CaseStudyQualityAnalyzer()

    if args.case:
        case_path = Path(args.case)
        metrics = analyzer.analyze_case(case_path)
        print(f"Case: {metrics.case_name}")
        print(f"  Overall: {metrics.overall_score:.1f}/100")
        print(f"  Authenticity: {metrics.authenticity_score:.1f}")
        print(f"  Efficiency: {metrics.efficiency_credibility:.1f}")
        print(f"  Insight: {metrics.insight_quality:.1f}")
        print(f"  Completeness: {metrics.completeness:.1f}")
        print(f"  Cross-Refs: {metrics.cross_references:.1f}")
        if metrics.issues:
            print("  Issues:")
            for issue in metrics.issues:
                print(f"    - {issue}")
        if metrics.strengths:
            print("  Strengths:")
            for strength in metrics.strengths:
                print(f"    - {strength}")
    else:
        metrics_list = analyzer.analyze_all()
        report = analyzer.generate_report(metrics_list)
        print(format_report(report))

    return 0


def cmd_validate_case_study(args: argparse.Namespace) -> int:
    """Validate case study structure."""
    from tools.scripts.validate_case_study import main as validate_main

    sys.argv = ["validate_case_study.py"] + args.rest
    return validate_main()


def cmd_create_case_study(args: argparse.Namespace) -> int:
    """Create new case study from template."""
    from tools.scripts.create_case_study import main as create_main

    sys.argv = ["create_case_study.py"] + args.rest
    create_main()
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    """Initialize a new JCode project (project.yaml generation).

    Forwards to .jcode/scripts/jcode-init.py — supports --lang/--template/--output.
    用法: jcode init -- --lang python --name foo
    （argparse REMAINDER 模式需要 -- 分隔符，与 create-case 一致）
    """
    root = get_project_root()
    init_script = root / ".jcode" / "scripts" / "jcode-init.py"
    if not init_script.exists():
        print(f"❌ 找不到 jcode-init 脚本: {init_script}")
        return 1
    forwarded = list(args.rest or [])
    # 去掉 argparse REMAINDER 自带的前导 '--' 分隔符
    forwarded = [a for a in forwarded if a != "--"]
    cmd = [sys.executable, str(init_script), *forwarded]
    # 转发式调用: run 透传退出码等价于 call, 且支持 timeout (P0)。
    return subprocess.run(cmd, timeout=300).returncode


def cmd_dor_check(args: argparse.Namespace) -> int:
    """Check Definition of Readiness."""
    from tools.scripts.dor_checker import DoRChecker

    checker = DoRChecker(get_project_root())
    intent = args.intent or "Default intent"
    result = checker.evaluate_intent(intent)

    print(f"DoR Check for: {intent}")
    print(f"  Passed: {result['passed']}")
    print(f"  Score: {result['score']}/7")
    if result.get("violations"):
        print("  Violations:")
        for v in result["violations"]:
            print(f"    - {v}")

    return 0 if result["passed"] else 1


def cmd_semantic_graph(args: argparse.Namespace) -> int:
    """Build and query semantic code graph."""
    from tools.scripts.semantic_code_graph import SemanticCodeGraph

    graph = SemanticCodeGraph(get_project_root())
    graph.build_graph()

    if args.query:
        results = graph.query_impact(args.query)
        print(f"Query: {args.query}")
        for r in results:
            print(f"  {r}")

    return 0


def cmd_arch_visualizer(args: argparse.Namespace) -> int:
    """Generate architecture visualizations."""
    from tools.scripts.arch_visualizer import (
        generate_mermaid_diagram,
        scan_python_imports,
    )

    graph = scan_python_imports(get_project_root())
    mermaid = generate_mermaid_diagram(graph)

    output_path = Path(args.output) if args.output else Path("architecture.md")
    output_path.write_text(
        f"## Architecture Dependency Graph\n\n```mermaid\n{mermaid}\n```\n",
        encoding="utf-8",
    )
    print(f"✅ Architecture visualization saved to: {output_path}")
    return 0


def cmd_metrics_telemetry(args: argparse.Namespace) -> int:
    """Collect and display metrics telemetry."""
    from tools.scripts.metrics_telemetry import MetricsTelemetry

    telemetry = MetricsTelemetry(get_project_root())
    metrics = telemetry.collect_metrics()
    print(f"Collected metrics: {metrics}")
    return 0


def cmd_audit_attestation(args: argparse.Namespace) -> int:
    """Generate audit attestation."""
    from tools.scripts.audit_attestation import AuditAttestationLedger

    ledger = AuditAttestationLedger(get_project_root())
    if args.intent:
        ledger.record_trace("MANUAL", {"intent": args.intent})
    report = ledger.generate_report()
    print(report)
    return 0
