"""adg_bootstrap 常量真源（ADR-133 拆分）。"""

from __future__ import annotations

from pathlib import Path

THIS_DIR = Path(__file__).parent
PROJECT_ROOT = THIS_DIR.parent.parent

# 核心治理脚本：目标项目 hooks 流程的最小依赖集
CORE_JCODE_SCRIPTS = [
    "_common.py",
    "governance-auditor.py",
    "context-sync.py",
    "hooks_runner.py",
]

# 完整模式额外脚本
EXTRA_JCODE_SCRIPTS = [
    "governance-docs-validator.py",
    "self-correction-loop.py",
    "multi_agent_orch.py",
]

# ai-dev-framework 中与语言无关的规则目录
FRAMEWORK_COMMON_DIRS = ["common", "domains", "frameworks", "scripts"]

# 支持的目标语言（对应 ai-dev-framework/languages/<lang>）
SUPPORTED_LANGUAGES = [
    "python",
    "go",
    "rust",
    "java",
    "typescript",
    "javascript",
    "kotlin",
    "csharp",
    "ruby",
    "php",
    "swift",
    "cpp",
]
