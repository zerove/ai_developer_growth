"""sync_issues CLI 域（拆分自 sync_issues，AST 逐字搬移）。

工厂、子命令执行与 CLI 入口原样迁入本模块；门面再导出保原导入面。
子模块互调一律经 _sync_issues_resolver._resolve_attr 解析门面属性
（ADR-103 模式），使测试替换门面符号在真实调用路径生效。
"""

from __future__ import annotations

import argparse
import os
from typing import TYPE_CHECKING

from tools.scripts._sync_issues_resolver import _resolve_attr

if TYPE_CHECKING:
    import argparse as _argparse_module

    from tools.scripts.sync_issues import GitHubProjectsSync

    argparse = _argparse_module


def create_sync_tool() -> GitHubProjectsSync:
    """创建同步器实例"""
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise ValueError("请设置 GITHUB_TOKEN 环境变量")

    return _resolve_attr("GitHubProjectsSync")(token, "", 0)  # 实际使用时需要传入 repo 和 project_number


# ==================== CLI 入口 ====================


def _execute_sync_command(sync: GitHubProjectsSync, args: argparse.Namespace) -> None:
    """执行同步子命令并打印 JSON 结果 (orchestrator).

    V2.19 P3-48 拆分: 从 B=7 / 19 行函数拆出 _dispatch_sync_command.
    主函数仅负责: 委托 dispatch + 打印 (None 表示无匹配).
    """
    result = _resolve_attr("_dispatch_sync_command")(sync, args)
    if result is not None:
        _resolve_attr("_print_json_result")(result)


def _run_with_sync(args: argparse.Namespace) -> int:
    """创建 sync 实例并执行子命令, 返 exit code.

    V2.19 P3-50 拆分: 从 main (B=6) 抽出.
    """
    try:
        sync = _resolve_attr("GitHubProjectsSync")(args.token, args.repo, args.project)
        _resolve_attr("_execute_sync_command")(sync, args)
        return 0
    except Exception as e:  # noqa: BLE001 -- CLI 顶层边界：构造 sync 与执行命令的失败统一转 exit 1
        print(f"错误: {e}")
        return 1


def main() -> int:
    """CLI 入口 (orchestrator).

    V2.19 P3-50 拆分: 从 B=6 / 20 行 main 拆出 2 个 helper.
    主函数仅负责: 解析参数 → 守卫命令存在 + token → 委托 run.
    """
    parser = _resolve_attr("_build_sync_parser")()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    token = _resolve_attr("_resolve_token")(args)
    if not token:
        print("错误: 请提供 GitHub Token (--token 或 GITHUB_TOKEN 环境变量)")
        return 1
    args.token = token
    return _resolve_attr("_run_with_sync")(args)
