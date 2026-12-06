"""sync_issues I/O 辅助。"""

from __future__ import annotations

import argparse
import json
import os


def _print_json_result(result: object) -> None:
    """以 JSON 格式打印同步子命令结果。"""
    print(json.dumps(result, indent=2, ensure_ascii=False))


def _resolve_token(args: argparse.Namespace) -> str | None:
    """解析 token: 优先 args.token, 其次 GITHUB_TOKEN 环境变量。"""
    if args.token:
        return str(args.token)
    return os.getenv("GITHUB_TOKEN")
