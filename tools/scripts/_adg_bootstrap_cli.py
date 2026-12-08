"""adg_bootstrap CLI 参数解析辅助。"""

from __future__ import annotations

import argparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ADG Bootstrap：治理能力移植到任意项目")
    parser.add_argument("target", help="目标项目路径")
    parser.add_argument("--langs", default="", help="逗号分隔的语言列表（默认自动探测）")
    parser.add_argument("--minimal", action="store_true", help="最小安装（仅核心脚本+公共规则）")
    return parser.parse_args()
