"""docker_build 命令行域真源：参数解析、组件选择与额外标签收集。"""

from __future__ import annotations

import argparse
from datetime import datetime

from tools.scripts._docker_build_config import COMPONENTS, DEFAULT_PLATFORMS, REGISTRY
from tools.scripts._docker_build_execution import get_git_sha


def _parse_build_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(
        prog="docker_build",
        description="JCode Platform Docker Build & Push",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument("--version", required=True, help="版本号 (如 v2.0.0)")
    parser.add_argument("--registry", default=REGISTRY, help="镜像仓库地址")
    parser.add_argument("--platforms", default=DEFAULT_PLATFORMS, help="目标平台 (逗号分隔)")
    parser.add_argument("--push", action="store_true", help="推送到镜像仓库")
    parser.add_argument("--no-push", dest="push", action="store_false", help="仅本地构建")
    parser.add_argument("--dry-run", action="store_true", help="试运行")
    parser.add_argument("--sbom", action="store_true", help="生成 SBOM")
    parser.add_argument("--sign", action="store_true", help="Cosign 签名")
    parser.add_argument("--components", help="指定组件 (逗号分隔)，默认全部")
    parser.add_argument("--extra-tags", help="额外标签 (逗号分隔)")
    parser.set_defaults(push=True)

    return parser.parse_args()


def _select_components(args: argparse.Namespace) -> list[tuple[str, str]] | None:
    """按 --components 过滤组件; 含未知组件时打印错误并返回 None。

    V2.20 P4-29 拆分: 抽 _filter_components 收口过滤逻辑,
    _print_unknown_components 收口错误打印.
    """
    if not args.components:
        return list(COMPONENTS)
    selected = [c.strip() for c in args.components.split(",")]
    components = _filter_components(selected)
    if len(components) != len(selected):
        _print_unknown_components(selected, components)
        return None
    return components


def _filter_components(selected: list[str]) -> list[tuple[str, str]]:
    """过滤 COMPONENTS 保留 selected 中命名的项.

    Args:
        selected: 用户指定的组件名列表

    Returns:
        [(name, dockerfile), ...] 匹配项
    """
    return [(name, df) for name, df in COMPONENTS if name in selected]


def _print_unknown_components(selected: list[str], matched: list[tuple[str, str]]) -> None:
    """打印未匹配的组件名 (错误信息).

    Args:
        selected: 用户指定的组件名列表
        matched: 实际匹配到的组件列表
    """
    known = {c[0] for c in COMPONENTS}
    unknown = set(selected) - known
    print(f"❌ 未知组件: {unknown}")


def _collect_extra_tags(args: argparse.Namespace) -> list[str]:
    """合并 --extra-tags、git sha 与时间戳标签。"""
    tags = [t.strip() for t in args.extra_tags.split(",")] if args.extra_tags else []
    git_sha = get_git_sha()
    if git_sha != "unknown":
        tags.append(f"sha-{git_sha}")
    tags.append(f"build-{datetime.now().strftime('%Y%m%d%H%M')}")
    return tags
