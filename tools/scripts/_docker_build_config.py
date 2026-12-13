"""docker_build 共享配置真源：仓库根、镜像仓库与组件列表。

常量仅落本模块单真源；门面与各子模块按原值引用，避免双真源漂移。
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
REGISTRY = "registry.example.com"  # 可通过环境变量覆盖
PROJECT = "jcode-platform"
DEFAULT_PLATFORMS = "linux/amd64,linux/arm64"

# 组件列表 (对应 Dockerfile 路径)
COMPONENTS = [
    ("jcode-api", "tools/scripts/Dockerfile.api"),
    ("jcode-orchestrator", "tools/scripts/Dockerfile.orchestrator"),
    ("jcode-quality-gate", "tools/scripts/Dockerfile.quality-gate"),
    ("jcode-semantic", "tools/scripts/Dockerfile.semantic"),
    ("jcode-audit", "tools/scripts/Dockerfile.audit"),
    ("jcode-chaos", "tools/scripts/Dockerfile.chaos"),
    ("jcode-retro", "tools/scripts/Dockerfile.retro"),
]

_SBOM_FAILURE = "__build_failure__"

__all__ = [
    "COMPONENTS",
    "DEFAULT_PLATFORMS",
    "PROJECT",
    "REGISTRY",
    "REPO_ROOT",
    "_SBOM_FAILURE",
]
