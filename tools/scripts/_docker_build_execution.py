"""docker_build 执行域真源：git 信息、镜像构建、SBOM 与签名。

run_cmd 调用点经门面解析器读取门面当前属性（ADR-103 模式），
使测试对门面 run_cmd 的字符串 patch 在本子模块调用点生效。
"""

from __future__ import annotations

import time
from pathlib import Path

from tools.scripts._docker_build_config import PROJECT
from tools.scripts._docker_build_helpers import _buildx_command, _print_component_header
from tools.scripts._docker_build_resolver import _resolve_attr


def get_git_sha() -> str:
    """获取 Git 短 SHA"""
    code, output = _resolve_attr("run_cmd")(["git", "rev-parse", "--short", "HEAD"])
    return output if code == 0 else "unknown"


def get_git_tag() -> str | None:
    """获取当前版本标签"""
    code, output = _resolve_attr("run_cmd")(["git", "describe", "--tags", "--exact-match", "--match=v*"])
    return output if code == 0 else None


def _build_tag_list(component: str, version: str, registry: str, extra_tags: list[str]) -> list[str]:
    """组装镜像标签列表。"""
    image_name = f"{registry}/{PROJECT}/{component}"
    tags = [f"{image_name}:{version}", f"{image_name}:latest"]
    tags.extend([f"{image_name}:{tag}" for tag in extra_tags])
    return tags


def build_image(
    component: str,
    dockerfile: str,
    version: str,
    platforms: str,
    registry: str,
    push: bool,
    dry_run: bool,
    extra_tags: list[str],
) -> tuple[bool, str]:
    """构建单个组件镜像"""
    tags = _build_tag_list(component, version, registry, extra_tags)
    cmd = _buildx_command(dockerfile, platforms, tags, push)

    _print_component_header(component, dockerfile, platforms, tags, push)

    if dry_run:
        print(f"🔍 试运行模式，命令: {' '.join(cmd)}")
        return True, ""

    start = time.time()
    code, output = _resolve_attr("run_cmd")(cmd, capture=False)
    elapsed = time.time() - start

    if code == 0:
        print(f"✅ {component} 构建成功 ({elapsed:.1f}s)")
        return True, ""
    print(f"❌ {component} 构建失败 ({elapsed:.1f}s)")
    print(output)
    return False, output


def generate_sbom(image: str, output_dir: Path) -> tuple[bool, str]:
    """生成 SBOM (使用 Syft)"""
    output_file = output_dir / f"{image.replace('/', '_').replace(':', '_')}.sbom.json"
    cmd = ["syft", image, "-o", f"json={output_file}"]

    print(f"生成 SBOM: {image} -> {output_file}")
    code, output = _resolve_attr("run_cmd")(cmd)

    if code == 0:
        print(f"✅ SBOM 生成成功: {output_file}")
        return True, str(output_file)
    else:
        print(f"❌ SBOM 生成失败: {output}")
        return False, output


def sign_image(image: str) -> bool:
    """Cosign 签名镜像"""
    cmd = ["cosign", "sign", "--yes", image]
    print(f"签名镜像: {image}")
    code, output = _resolve_attr("run_cmd")(cmd, capture=False)
    return code == 0


def verify_signature(image: str) -> bool:
    """验证镜像签名"""
    cmd = ["cosign", "verify", image]
    code, output = _resolve_attr("run_cmd")(cmd)
    return code == 0
