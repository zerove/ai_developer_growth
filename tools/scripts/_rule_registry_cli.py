"""rule_registry CLI 域真源（ADR-139）：参数解析与 main 分发。

_build_parser 由原 main 逐字抽出（基线函数级条目消除）；
main 分发经门面解析 handle_error，子命令 func 经门面解析同名符号。
"""

from __future__ import annotations

import argparse
import sys

from tools.scripts._common import handle_error as handle_error
from tools.scripts._rule_registry_cmds import cmd_info as cmd_info
from tools.scripts._rule_registry_cmds import cmd_init as cmd_init
from tools.scripts._rule_registry_cmds import cmd_install as cmd_install
from tools.scripts._rule_registry_cmds import cmd_list as cmd_list
from tools.scripts._rule_registry_cmds import cmd_publish as cmd_publish
from tools.scripts._rule_registry_cmds import cmd_remove as cmd_remove
from tools.scripts._rule_registry_cmds import cmd_search as cmd_search
from tools.scripts._rule_registry_resolver import _resolve_attr as _resolve_attr


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rule Registry - Central registry for rule packs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # init
    p = subparsers.add_parser("init", help="初始化注册表")
    p.set_defaults(func=_resolve_attr("cmd_init"))

    # list
    p = subparsers.add_parser("list", help="列出所有规则包")
    p.set_defaults(func=_resolve_attr("cmd_list"))

    # publish
    p = subparsers.add_parser("publish", help="发布规则包")
    p.add_argument("file", help="规则包 YAML 文件")
    p.add_argument("--name", help="规则包名称 (默认: 文件名)")
    p.add_argument("--version", help="版本号 (默认: 1.0.0)")
    p.add_argument("--description", help="规则包描述")
    p.add_argument("--tags", help="标签 (逗号分隔)")
    p.set_defaults(func=_resolve_attr("cmd_publish"))

    # install
    p = subparsers.add_parser("install", help="安装规则包到项目")
    p.add_argument("name", help="规则包名称")
    p.add_argument("--dest", default=".", help="目标目录")
    p.set_defaults(func=_resolve_attr("cmd_install"))

    # search
    p = subparsers.add_parser("search", help="搜索规则包")
    p.add_argument("query", help="搜索关键词")
    p.set_defaults(func=_resolve_attr("cmd_search"))

    # info
    p = subparsers.add_parser("info", help="查看规则包详情")
    p.add_argument("name", help="规则包名称")
    p.set_defaults(func=_resolve_attr("cmd_info"))

    # remove
    p = subparsers.add_parser("remove", help="移除规则包")
    p.add_argument("name", help="规则包名称")
    p.set_defaults(func=_resolve_attr("cmd_remove"))

    return parser


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return 0

    try:
        args.func(args)
        return 0
    except Exception as e:  # noqa: BLE001 -- CLI 顶层命令分发边界，失败经 handle_error 转 exit 1
        _resolve_attr("handle_error")(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
