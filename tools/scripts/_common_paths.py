"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from tools.scripts._paths import get_project_root


def ruff_command(*args: str) -> list[str]:
    """以项目解释器前台调用 ruff（`python -m ruff ...`).

    本地门禁必须走 `.venv/bin/python`（3.11，ruff==0.17.6 锁定），
    裸 `ruff` 会走 PATH 解析——可能命中 mise 安装的其他版本，导致 lint/format
    与 CI（已锁定 0.17.6）结果漂移。
    """
    return [sys.executable, "-m", "ruff", *args]


def rules_dir() -> Path:
    """Return the ai-dev-framework directory.

    Search order (first found wins):
    1. Project local: {project_root}/ai-dev-framework/
    2. Environment variable: $JCODE_GOVERNANCE_DIR
    3. jcode user-wide install: ~/.jcode/governance/ai-dev-framework/
    4. User config: ~/.config/adg/framework/
    5. Fallback: {project_root}/ai-dev-framework/ (original)
    """
    project_path = get_project_root() / "ai-dev-framework"

    # 1. Local project
    if project_path.exists():
        return project_path

    # 2. Env var
    env_path = Path(os.environ.get("JCODE_GOVERNANCE_DIR", ""))
    if env_path and env_path.exists():
        return env_path

    # 3. jcode user-wide install
    jcode_path = Path.home() / ".jcode" / "governance" / "ai-dev-framework"
    if jcode_path.exists():
        return jcode_path

    # 4. User config
    config_path = Path.home() / ".config" / "adg" / "framework"
    if config_path.exists():
        return config_path

    # 5. Fallback
    return project_path


def framework_dir() -> Path:
    """Alias for rules_dir (used by marketplace)."""
    return rules_dir()


GOVERNANCE_DOCS: list[str] = [
    "docs/efficiency/ai-code-generation-quality.md",
    "docs/efficiency/ai-model-selection.md",
    "docs/efficiency/ai-sdlc.md",
    "docs/efficiency/ai-code-review-checklist.md",
    "docs/efficiency/ai-nondeterministic-testing.md",
    "docs/efficiency/ai-hallucination-mitigation.md",
    "docs/efficiency/ai-code-licensing.md",
    "docs/efficiency/ai-dev-environment.md",
    "docs/efficiency/ai-context-window-management.md",
    "docs/efficiency/ai-performance-benchmarks.md",
    "docs/efficiency/ai-debugging-standards.md",
    "docs/efficiency/ai-version-control.md",
    "docs/efficiency/ai-deployment-operations.md",
    "docs/efficiency/ai-developer-training.md",
    "docs/efficiency/ai-dev-toolchain.md",
]
