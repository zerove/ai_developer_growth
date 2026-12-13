"""docker_build 主流程域真源：预检、逐组件构建编排与汇总打印。

预检内的 run_cmd 调用点经门面解析器读取门面当前属性（ADR-103 模式），
使测试对门面 run_cmd 的字符串 patch 在本子模块调用点生效。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.scripts._docker_build_config import _SBOM_FAILURE, PROJECT
from tools.scripts._docker_build_execution import build_image, generate_sbom, sign_image
from tools.scripts._docker_build_helpers import _print_sbom_list, _print_signature_note, _print_summary_header
from tools.scripts._docker_build_resolver import _resolve_attr


def _print_build_header(args: argparse.Namespace, components: list[tuple[str, str]]) -> None:
    """打印构建信息头。"""
    print(f"\n{'=' * 60}")
    print("JCode Platform Docker Build")
    print(f"版本: {args.version}")
    print(f"仓库: {args.registry}")
    print(f"平台: {args.platforms}")
    print(f"推送: {'是' if args.push else '否'}")
    print(f"SBOM: {'是' if args.sbom else '否'}")
    print(f"签名: {'是' if args.sign else '否'}")
    print(f"组件: {', '.join(c[0] for c in components)}")
    print(f"{'=' * 60}\n")


def _preflight_checks(components: list[tuple[str, str]], dry_run: bool = False) -> bool:
    """验证 Dockerfile 存在与 buildx 可用。

    Args:
        components: (name, dockerfile) 对列表
        dry_run: dry-run 模式下跳过全部 buildx 探测/builder 创建
            (`docker buildx version`/`create --bootstrap` 在本环境实测 ~2.9s/次；
            dry-run 不实际构建，这些开销没有产出价值，真实构建路径保留)。
    """
    for name, df in components:
        if not Path(df).exists():
            print(f"❌ Dockerfile 不存在: {df}")
            return False

    if dry_run:
        return True

    code, _ = _resolve_attr("run_cmd")(["docker", "buildx", "version"])
    if code != 0:
        print("❌ docker buildx 不可用")
        return False

    # 创建/使用 builder (失败不阻断, 后续构建会给出明确错误)
    _resolve_attr("run_cmd")(
        [
            "docker",
            "buildx",
            "create",
            "--name",
            "jcode-builder",
            "--use",
            "--bootstrap",
        ],
        capture=False,
    )
    return True


def _build_all_components(
    args: argparse.Namespace,
    components: list[tuple[str, str]],
    extra_tags: list[str],
    sbom_dir: Path,
) -> tuple[list[str], list[str]]:
    """逐组件构建, 返回 (失败列表, SBOM 文件列表)。

    V2.20 P4-30 拆分: 抽 _build_single_component 收口单组件构建 + SBOM + 签名,
    主函数仅遍历 + 收集结果 (用 SBOM_FAILURE sentinel 区分失败).
    """
    failed: list[str] = []
    sbom_files: list[str] = []

    for name, dockerfile in components:
        sbom_file = _build_single_component(name, dockerfile, args, extra_tags, sbom_dir)
        if sbom_file == _SBOM_FAILURE:
            failed.append(name)
        elif sbom_file is not None:
            sbom_files.append(sbom_file)

    return failed, sbom_files


def _build_single_component(
    name: str,
    dockerfile: str,
    args: argparse.Namespace,
    extra_tags: list[str],
    sbom_dir: Path,
) -> str | None:
    """构建单个组件 (含 SBOM + 签名).

    Args:
        name: 组件名
        dockerfile: Dockerfile 路径
        args: CLI 参数
        extra_tags: 额外 tags
        sbom_dir: SBOM 输出目录

    Returns:
        SBOM 文件路径 (None if 成功但不需要 SBOM),
        或 _SBOM_FAILURE sentinel (构建失败)
    """
    success, err = build_image(
        component=name,
        dockerfile=dockerfile,
        version=args.version,
        platforms=args.platforms,
        registry=args.registry,
        push=args.push,
        dry_run=args.dry_run,
        extra_tags=extra_tags,
    )
    if not success:
        return _SBOM_FAILURE

    image_ref = f"{args.registry}/{PROJECT}/{name}:{args.version}"

    sbom_file: str | None = None
    if args.sbom and not args.dry_run:
        ok, sbom_path = generate_sbom(image_ref, sbom_dir)
        if ok:
            sbom_file = sbom_path

    if args.sign and not args.dry_run and not sign_image(image_ref):
        print(f"⚠️ {name} 签名失败")

    return sbom_file


def _print_summary(
    args: argparse.Namespace,
    components: list[tuple[str, str]],
    failed: list[str],
    sbom_files: list[str],
) -> int:
    """打印构建汇总; 有失败返回 1。

    V2.20 P4-31 拆分: 抽 _print_summary_header / _print_sbom_list / _print_signature_note
    收口各段打印, 主函数仅判定 + 委托.
    """
    _print_summary_header(args, components, failed)
    if failed:
        return 1
    _print_sbom_list(args, sbom_files)
    _print_signature_note(args)
    print("\n✅ 所有组件构建成功!")
    return 0
