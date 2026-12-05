"""docker_build 的纯命令构造/输出辅助函数。"""

from __future__ import annotations

import argparse


def _buildx_command(dockerfile: str, platforms: str, tags: list[str], push: bool) -> list[str]:
    """构造 docker buildx build 命令。"""
    cmd = [
        "docker",
        "buildx",
        "build",
        "--platform",
        platforms,
        "-f",
        dockerfile,
    ]
    for tag in tags:
        cmd.extend(["-t", tag])
    cmd.append("--push" if push else "--load")
    cmd.append(".")
    return cmd


def _print_component_header(component: str, dockerfile: str, platforms: str, tags: list[str], push: bool) -> None:
    """打印组件构建信息头。"""
    print(f"\n{'=' * 60}")
    print(f"构建组件: {component}")
    print(f"Dockerfile: {dockerfile}")
    print(f"平台: {platforms}")
    print(f"标签: {', '.join(tags)}")
    print(f"推送: {'是' if push else '否 (本地加载)'}")
    print(f"{'=' * 60}")


def _print_summary_header(
    args: argparse.Namespace,
    components: list[tuple[str, str]],
    failed: list[str],
) -> None:
    """打印汇总头 (版本 + 成功/失败计数)."""
    print(f"\n{'=' * 60}")
    print("构建汇总")
    print(f"{'=' * 60}")
    print(f"版本: {args.version}")
    print(f"成功: {len(components) - len(failed)}/{len(components)}")
    if failed:
        print(f"失败: {', '.join(failed)}")


def _print_sbom_list(args: argparse.Namespace, sbom_files: list[str]) -> None:
    """打印 SBOM 文件列表 (仅当启用 SBOM 且有文件)."""
    if not (args.sbom and sbom_files):
        return
    print("\nSBOM 文件:")
    for f in sbom_files:
        print(f"  {f}")


def _print_signature_note(args: argparse.Namespace) -> None:
    """打印签名完成提示 (仅当启用签名)."""
    if not args.sign:
        return
    print("\n✅ 所有镜像已签名")
