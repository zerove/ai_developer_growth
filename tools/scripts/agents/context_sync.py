#!/usr/bin/env python3
"""
jcode Skill Runner - 上下文同步

将 examples/ai-context-sync 重构为 JCode 技能，集成到 hooks 流程中。

用法:
    python .jcode/scripts/context-sync.py sync --project-root .
    python .jcode/scripts/context-sync.py validate --context-file CONTEXT.md --adr-file ADR.md
    python .jcode/scripts/context-sync.py audit --spec-file SPEC.md
    python .jcode/scripts/context-sync.py evolve

实现按职责拆分 (ADR-090 结构限额): 组件在 _context_components, 工作流编排在
_context_manager, 本模块仅保留补丁点真源 (run_command/print_* 别名) 与
模块级入口转发, 公开面与测试补丁语义不变。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from tools.scripts._common import print_check, print_section, run_command  # noqa: E402,F401
from tools.scripts.agents._context_components import (  # noqa: E402,F401
    ArchitectureGuard,
    ContextConfig,
    ContextSlicer,
    ContextSynthesizer,
    GitAnalyzer,
    ParallelExecutor,
    SpecAuditor,
    SpecificationEvolution,
    TestResult,
    TestRunner,
)
from tools.scripts.agents._context_manager import ContextSyncManager  # noqa: E402,F401

# 输出兼容别名: 与原单文件时模块内 print 恒存在等价 (测试以 cs.print = lambda... 捕获)。
print = globals().get("print", __builtins__["print"] if isinstance(__builtins__, dict) else __builtins__.print)  # noqa: A001,F821


def sync_context(project_root: str, context_file: str, adr_file: str, *, check_only: bool = False) -> int:
    config = ContextConfig(context_file=context_file, adr_file=adr_file)
    manager = ContextSyncManager(config)
    return manager.sync_context(project_root, check_only=check_only)


def validate_context(context_file: str, adr_file: str) -> int:
    config = ContextConfig(context_file=context_file, adr_file=adr_file)
    manager = ContextSyncManager(config)
    return manager.validate_context(context_file, adr_file)


def audit_spec(spec_file: str, diff: str = "", *, allow_missing_spec: bool = False) -> int:
    """审计代码变更的规范合规性; 缺规范文件默认失败 (见 audit_spec)."""
    config = ContextConfig(spec_file=spec_file)
    manager = ContextSyncManager(config)
    if allow_missing_spec and not Path(spec_file).exists():
        print_section("规范审计")
        print_check(f"规范文件不存在 (已显式放行): {spec_file}", True)
        return 0
    return manager.audit_spec(spec_file, diff)


def check_evolution() -> int:
    config = ContextConfig()
    manager = ContextSyncManager(config)
    return manager.check_evolution()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="上下文同步 - JCode 技能")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # sync 子命令
    sync_parser = subparsers.add_parser("sync", help="同步上下文 (分析 Git 变更 -> 更新 CONTEXT.md/ADR.md)")
    sync_parser.add_argument("--project-root", default=".", help="项目根目录 (默认: .)")
    sync_parser.add_argument("--context-file", default="CONTEXT.md", help="上下文文件 (默认: CONTEXT.md)")
    sync_parser.add_argument("--adr-file", default="ADR.md", help="ADR 文件 (默认: ADR.md)")
    sync_parser.add_argument(
        "--check",
        action="store_true",
        help="仅分析不写入文件（提交钩子/CI 等无副作用场景）",
    )

    # validate 子命令
    validate_parser = subparsers.add_parser("validate", help="验证 CONTEXT.md 和 ADR.md 格式")
    validate_parser.add_argument("--context-file", default="CONTEXT.md", help="上下文文件 (默认: CONTEXT.md)")
    validate_parser.add_argument("--adr-file", default="ADR.md", help="ADR 文件 (默认: ADR.md)")

    # audit 子命令
    audit_parser = subparsers.add_parser("audit", help="审计代码变更是否符合规范 (SPEC.md 为规范来源)")
    audit_parser.add_argument("--spec-file", default="SPEC.md", help="规范文件 (默认: SPEC.md)")
    audit_parser.add_argument("--diff", default="", help="待审计的代码 diff 文本; 省略则以规范文件正文为对象 (自检)")
    audit_parser.add_argument(
        "--allow-missing-spec",
        action="store_true",
        help="规范文件缺失时显式放行 (默认失败, 关闭 fail-open)",
    )

    # evolve 子命令
    subparsers.add_parser("evolve", help="检查规范演化机会")

    args = parser.parse_args(argv)

    if args.command == "sync":
        return sync_context(args.project_root, args.context_file, args.adr_file, check_only=args.check)
    elif args.command == "validate":
        return validate_context(args.context_file, args.adr_file)
    elif args.command == "audit":
        return audit_spec(args.spec_file, args.diff, allow_missing_spec=args.allow_missing_spec)
    elif args.command == "evolve":
        return check_evolution()
    parser.print_help()
    return 1


__all__ = [
    "ArchitectureGuard",
    "ContextConfig",
    "ContextSlicer",
    "ContextSyncManager",
    "ContextSynthesizer",
    "GitAnalyzer",
    "ParallelExecutor",
    "SpecAuditor",
    "SpecificationEvolution",
    "TestResult",
    "TestRunner",
    "audit_spec",
    "check_evolution",
    "main",
    "sync_context",
    "validate_context",
]


if __name__ == "__main__":
    raise SystemExit(main())
