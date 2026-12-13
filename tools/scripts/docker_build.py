#!/usr/bin/env python3
"""
JCode Platform - Docker Build & Push Script

功能:
- 多架构 Docker 镜像构建 (amd64/arm64)
- 多标签管理 (语义化版本、latest、git-sha)
- SBOM 生成
- 推送到容器镜像仓库

用法:
    python -m tools.scripts.docker_build --version v2.0.0 --push
    python -m tools.scripts.docker_build --version v2.0.0 --platform linux/amd64,linux/arm64 --dry-run
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.scripts._docker_build_cli import (
    _collect_extra_tags,
    _filter_components,
    _parse_build_args,
    _print_unknown_components,
    _select_components,
)
from tools.scripts._docker_build_config import (
    _SBOM_FAILURE,
    COMPONENTS,
    DEFAULT_PLATFORMS,
    PROJECT,
    REGISTRY,
    REPO_ROOT,
)
from tools.scripts._docker_build_execution import (
    _build_tag_list,
    build_image,
    generate_sbom,
    get_git_sha,
    get_git_tag,
    sign_image,
    verify_signature,
)
from tools.scripts._docker_build_flow import (
    _build_all_components,
    _build_single_component,
    _preflight_checks,
    _print_build_header,
    _print_summary,
)
from tools.scripts._docker_build_helpers import (
    _buildx_command,
    _print_component_header,
    _print_sbom_list,
    _print_signature_note,
    _print_summary_header,
)
from tools.scripts._docker_build_resolver import _resolve_attr

__all__ = [
    "COMPONENTS",
    "DEFAULT_PLATFORMS",
    "PROJECT",
    "REGISTRY",
    "REPO_ROOT",
    "_SBOM_FAILURE",
    "_build_all_components",
    "_build_single_component",
    "_build_tag_list",
    "_buildx_command",
    "_collect_extra_tags",
    "_filter_components",
    "_parse_build_args",
    "_preflight_checks",
    "_print_build_header",
    "_print_component_header",
    "_print_sbom_list",
    "_print_signature_note",
    "_print_summary",
    "_print_summary_header",
    "_print_unknown_components",
    "_select_components",
    "build_image",
    "generate_sbom",
    "get_git_sha",
    "get_git_tag",
    "main",
    "run_cmd",
    "sign_image",
    "verify_signature",
]


def run_cmd(
    cmd: list[str],
    cwd: Path | None = None,
    capture: bool = True,
    env: dict[str, str] | None = None,
) -> tuple[int, str]:
    """运行命令"""
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd or Path(__file__).parent.parent.parent,
            capture_output=capture,
            text=True,
            check=False,
            env=env,
            timeout=300,
        )
        return result.returncode, (result.stdout + result.stderr).strip()
    except (subprocess.SubprocessError, OSError) as e:  # noqa: BLE001 -- 子进程执行边界，失败转 (1, str(e))
        return 1, str(e)


def main() -> int:
    args = _parse_build_args()

    components = _select_components(args)
    if components is None:
        return 1

    extra_tags = _collect_extra_tags(args)

    sbom_dir = Path("sbom") / args.version.lstrip("v")
    if args.sbom:
        sbom_dir.mkdir(parents=True, exist_ok=True)

    _print_build_header(args, components)

    if not _preflight_checks(components, dry_run=args.dry_run):
        return 1

    failed, sbom_files = _build_all_components(args, components, extra_tags, sbom_dir)
    return _print_summary(args, components, failed, sbom_files)


if __name__ == "__main__":
    sys.exit(_resolve_attr("main")())
