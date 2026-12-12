"""hooks_runner secret-scan 域（拆分自 hooks_runner，P2#2）。

``scan_secrets`` 与同域兄弟调用经门面解析（保住测试对门面
``scan_secrets`` 的替换面）；函数体由 AST 段落逐字搬移。
"""

from __future__ import annotations

import argparse

from tools.scripts._hooks_runner_resolver import _facade
from tools.scripts.secret_scanner import SecretScanResult


def _print_secret_text(result: SecretScanResult) -> None:
    """打印 secret 扫描 text 格式结果.

    V2.17 P2-3 拆分: 从 _handle_secret_scan (C=13) 抽出.
    """
    if result.findings:
        print(f"❌ Found {len(result.findings)} secret(s):")
        for f in result.findings:
            print(f"  [{f.severity.upper()}] {f.tool}:{f.rule_id} in {f.file}:{f.line}")
            if f.secret:
                print(f"    Secret: {f.secret[:50]}...")
    else:
        print("✅ No secrets found")
    print(f"\nScanned in {result.scan_duration_ms}ms using {', '.join(result.tools_used)}")
    if result.errors:
        print(f"Errors: {', '.join(result.errors)}")


def _output_secret_result(result: SecretScanResult, args: argparse.Namespace) -> None:
    """根据 format 输出 secret 扫描结果到 stdout.

    V2.17 P2-3 拆分: 从 _handle_secret_scan (C=13) 抽出.
    """
    if args.format == "text":
        _facade()._print_secret_text(result)
    elif args.format == "json" and not args.output:
        print(result.to_json())
    elif args.format == "sarif" and not args.output:
        import json

        print(json.dumps(result.to_sarif(), indent=2))


def _handle_secret_scan(args: argparse.Namespace) -> int:
    """Handle secret-scan command (orchestrator).

    V2.17 P2-3 拆分: 从 C=13 / 60 行拆出 2 个输出 helper.
    """
    tools = None
    if args.tools:
        tools = [t.strip() for t in args.tools.split(",")]

    result = _facade().scan_secrets(
        args.path,
        tools=tools,
        scan_workspace=args.workspace,
        scan_git_history=args.history,
        scan_pr_diff=args.pr_diff,
        output_format=args.format,
        output_file=args.output,
    )

    _facade()._output_secret_result(result, args)
    if result.findings:
        return 1
    # 工具缺失时扫描返回 0 条findings。若不区分, "没扫到" 会被当成 "干净",
    # 即扫描器静默失效反而让门禁通过 (fail-open)。
    if not result.tools_used:
        print(f"❌ 无任何密钥扫描工具可用, 扫描结果不可信: {', '.join(result.errors) or '未知原因'}")
        return 1
    return 0
