#!/usr/bin/env python3
"""ADG Bootstrap — 把本项目的治理能力一键移植到任意项目。

用法（在本项目根目录执行）:
    python tools/scripts/adg_bootstrap.py /path/to/target-project
    python tools/scripts/adg_bootstrap.py /path/to/target --langs go,typescript
    python tools/scripts/adg_bootstrap.py /path/to/target --minimal

移植内容:
    1. .jcode/hooks.json          统一 hook 运行器配置（按目标语言裁剪）
    2. .jcode/scripts/            核心治理脚本（governance-auditor/context-sync 等）
    3. adg CLI 规则               ai-dev-framework 规则集（按语言选择）
    4. pre-commit 配置            质量门禁钩子
    5. AGENTS.md 片段             AI 协作规范注入

目标项目无需安装本项目，仅依赖 Python 3.11+。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tools.scripts._adg_bootstrap_cli import parse_args as parse_args
from tools.scripts._adg_bootstrap_constants import CORE_JCODE_SCRIPTS as CORE_JCODE_SCRIPTS
from tools.scripts._adg_bootstrap_constants import EXTRA_JCODE_SCRIPTS as EXTRA_JCODE_SCRIPTS
from tools.scripts._adg_bootstrap_constants import FRAMEWORK_COMMON_DIRS as FRAMEWORK_COMMON_DIRS
from tools.scripts._adg_bootstrap_constants import PROJECT_ROOT as PROJECT_ROOT
from tools.scripts._adg_bootstrap_constants import SUPPORTED_LANGUAGES as SUPPORTED_LANGUAGES
from tools.scripts._adg_bootstrap_constants import THIS_DIR as THIS_DIR
from tools.scripts._adg_bootstrap_copy import _FACADE_SUBMODULES as _FACADE_SUBMODULES
from tools.scripts._adg_bootstrap_copy import adapt_hooks_config as adapt_hooks_config
from tools.scripts._adg_bootstrap_copy import copy_framework_rules as copy_framework_rules
from tools.scripts._adg_bootstrap_copy import copy_jcode_scripts as copy_jcode_scripts
from tools.scripts._adg_bootstrap_copy import copy_tools_scripts as copy_tools_scripts
from tools.scripts._adg_bootstrap_detect import _detect_by_markers as _detect_by_markers
from tools.scripts._adg_bootstrap_detect_ext import _detect_by_extensions as _detect_by_extensions
from tools.scripts._adg_bootstrap_detect_ext import detect_target_languages as detect_target_languages
from tools.scripts._adg_bootstrap_write import copy_adg_cli as copy_adg_cli
from tools.scripts._adg_bootstrap_write import inject_agents_md as inject_agents_md
from tools.scripts._adg_bootstrap_write import print_next_steps as print_next_steps
from tools.scripts._adg_bootstrap_write import write_adg_exclude as write_adg_exclude
from tools.scripts._adg_bootstrap_write import write_precommit as write_precommit
from tools.scripts._adg_bootstrap_write import write_requirements as write_requirements

__all__ = [
    "CORE_JCODE_SCRIPTS",
    "EXTRA_JCODE_SCRIPTS",
    "FRAMEWORK_COMMON_DIRS",
    "PROJECT_ROOT",
    "SUPPORTED_LANGUAGES",
    "THIS_DIR",
    "_FACADE_SUBMODULES",
    "_detect_by_extensions",
    "_detect_by_markers",
    "adapt_hooks_config",
    "copy_adg_cli",
    "copy_framework_rules",
    "copy_jcode_scripts",
    "copy_tools_scripts",
    "detect_target_languages",
    "inject_agents_md",
    "main",
    "parse_args",
    "print_next_steps",
    "resolve_languages",
    "validate_target",
    "write_adg_exclude",
    "write_precommit",
    "write_requirements",
]


def validate_target(raw: str) -> Path:
    """校验目标路径，失败时打印原因并抛出 SystemExit。"""
    target = Path(raw).resolve()
    if not target.exists():
        print(f"❌ 目标目录不存在: {target}")
        raise SystemExit(1)
    if target == PROJECT_ROOT:
        print("❌ 不能把治理装到源项目自身")
        raise SystemExit(1)
    return target


def resolve_languages(args: argparse.Namespace, target: Path) -> list[str]:
    langs = [lang.strip() for lang in args.langs.split(",") if lang.strip()] or detect_target_languages(target)
    unknown = [lang for lang in langs if lang not in SUPPORTED_LANGUAGES]
    if unknown:
        print(f"❌ 不支持的语言: {unknown}（支持: {SUPPORTED_LANGUAGES}）")
        raise SystemExit(1)
    return langs


def main() -> int:
    args = parse_args()
    target = validate_target(args.target)
    langs = resolve_languages(args, target)

    mode = "minimal" if args.minimal else "full"
    print(f"🚀 移植 ADG 治理能力 → {target}")
    print(f"   语言: {langs} | 模式: {mode}")

    n_scripts = copy_jcode_scripts(target, args.minimal)
    print(f"  ✅ .jcode/scripts: {n_scripts} 个脚本")

    n_deps = copy_tools_scripts(target, args.minimal)
    print(f"  ✅ tools/scripts: {n_deps} 个运行时依赖")

    if adapt_hooks_config(target, langs):
        print("  ✅ .jcode/hooks.json: 已按语言适配")

    if not args.minimal:
        copy_adg_cli(target)

    n_rules = copy_framework_rules(target, langs, args.minimal)
    print(f"  ✅ .adg/framework: {n_rules} 个规则目录")

    try:
        write_precommit(target)
        print("  ✅ .pre-commit-config.yaml: 已生成")
    except ImportError:
        print("  ⚠️ 缺 pyyaml，跳过 pre-commit 配置（pip install pyyaml 后重跑）")

    inject_agents_md(target, langs)
    print("  ✅ AGENTS.md: 已注入使用说明")

    # 防止规则引擎扫描治理设施自身 + 输出目标依赖清单
    write_adg_exclude(target)
    write_requirements(target, args.minimal)
    print_next_steps(langs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
