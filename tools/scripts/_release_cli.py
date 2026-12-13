"""release CLI 域真源（ADR-137）：cmd_* 处理器与 main 分发。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path as Path

from tools.scripts._release_core import CHANGELOG_PATH as CHANGELOG_PATH
from tools.scripts._release_core import PYPROJECT_PATH as PYPROJECT_PATH
from tools.scripts._release_core import VERSION_FILE as VERSION_FILE
from tools.scripts._release_core import VERSION_TYPES as VERSION_TYPES
from tools.scripts._release_core import bump_version as bump_version
from tools.scripts._release_core import create_git_tag as create_git_tag
from tools.scripts._release_core import generate_changelog_entry as generate_changelog_entry
from tools.scripts._release_core import get_current_version as get_current_version
from tools.scripts._release_core import get_git_log as get_git_log
from tools.scripts._release_core import get_last_tag as get_last_tag
from tools.scripts._release_core import push_git_tag as push_git_tag
from tools.scripts._release_core import run_cmd as run_cmd
from tools.scripts._release_core import update_changelog as update_changelog
from tools.scripts._release_core import update_version_files as update_version_files
from tools.scripts._release_resolver import _resolve_attr


def cmd_version(args: argparse.Namespace) -> int:
    """显示当前版本"""
    print(_resolve_attr("get_current_version")())
    return 0


def cmd_bump(args: argparse.Namespace) -> int:
    """版本递增"""
    current = _resolve_attr("get_current_version")()
    new_version = _resolve_attr("bump_version")(current, args.type)
    print(f"当前版本: {current}")
    print(f"新版本: {new_version}")

    if args.dry_run:
        print("🔍 试运行模式，不写入文件")
        return 0

    # 获取最后标签后的提交
    last_tag = _resolve_attr("get_last_tag")()
    commits = _resolve_attr("get_git_log")(last_tag)

    # 生成 CHANGELOG
    entry = _resolve_attr("generate_changelog_entry")(new_version, commits)
    _resolve_attr("update_changelog")(new_version, entry)

    # 更新版本文件
    _resolve_attr("update_version_files")(new_version)

    # Git 提交
    _resolve_attr("run_cmd")(["git", "add", "CHANGELOG.md", "pyproject.toml", "VERSION"])
    commit_msg = f"chore: release v{new_version}"
    _resolve_attr("run_cmd")(["git", "commit", "-m", commit_msg])

    # 创建标签
    _resolve_attr("create_git_tag")(new_version)

    print(f"✅ 版本已更新至 v{new_version}")
    if not args.no_push:
        _resolve_attr("run_cmd")(["git", "push"])
        _resolve_attr("push_git_tag")(f"v{new_version}")
        print("✅ 已推送到远程")

    return 0


def cmd_changelog(args: argparse.Namespace) -> int:
    """生成/更新 CHANGELOG"""
    version = args.version or _resolve_attr("get_current_version")()
    last_tag = _resolve_attr("get_last_tag")()
    commits = _resolve_attr("get_git_log")(last_tag)
    entry = _resolve_attr("generate_changelog_entry")(version, commits)

    if args.dry_run:
        print(entry)
        return 0

    _resolve_attr("update_changelog")(version, entry)
    print(f"✅ CHANGELOG 已更新 (版本: {version})")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    """验证版本一致性"""
    version = _resolve_attr("get_current_version")()
    print(f"当前版本: {version}")

    # 检查 pyproject.toml
    if _resolve_attr("PYPROJECT_PATH").exists():
        content = _resolve_attr("PYPROJECT_PATH").read_text()
        match = re.search(r'version\s*=\s*"([^"]+)"', content)
        if match and match.group(1) != version:
            print(f"❌ pyproject.toml 版本不一致: {match.group(1)} != {version}")
            return 1

    # 检查 VERSION 文件
    if _resolve_attr("VERSION_FILE").exists():
        file_version = _resolve_attr("VERSION_FILE").read_text().strip()
        if file_version != version:
            print(f"❌ VERSION 文件不一致: {file_version} != {version}")
            return 1

    # 检查 Git 标签
    last_tag = _resolve_attr("get_last_tag")()
    if last_tag and last_tag.lstrip("v") != version:
        print(f"⚠️  最新标签 ({last_tag}) 与当前版本 ({version}) 不一致")

    print("✅ 版本一致性验证通过")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="release",
        description="JCode Platform Release Automation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python release.py --version v2.0.0 --changelog
  python release.py --bump patch
  python release.py --bump minor --dry-run
  python release.py --verify
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # version
    subparsers.add_parser("version", help="显示当前版本")

    # bump
    bump_parser = subparsers.add_parser("bump", help="版本递增")
    bump_parser.add_argument("type", choices=VERSION_TYPES, help="版本类型")
    bump_parser.add_argument("--dry-run", action="store_true", help="试运行")
    bump_parser.add_argument("--no-push", action="store_true", help="不推送到远程")

    # changelog
    cl_parser = subparsers.add_parser("changelog", help="生成/更新 CHANGELOG")
    cl_parser.add_argument("--version", help="指定版本")
    cl_parser.add_argument("--dry-run", action="store_true", help="仅打印不写入")

    # verify
    subparsers.add_parser("verify", help="验证版本一致性")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    handlers = {
        "version": _resolve_attr("cmd_version"),
        "bump": _resolve_attr("cmd_bump"),
        "changelog": _resolve_attr("cmd_changelog"),
        "verify": _resolve_attr("cmd_verify"),
    }

    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
