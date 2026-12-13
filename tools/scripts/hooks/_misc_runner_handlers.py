"""misc_runner 其余命令域 handler 真源（install/learn/db/dashboard/docs）。

从 ``misc_runner.py`` 按 AST 段落逐字搬移 6 个 handler，函数体零改动。
patch 面审计结论：以下调用均不经门面属性 patch，故沿用子模块绑定——
``_handle_db_maintain`` 内 ``_close_store_quietly`` 为同簇直调（测试仅直接
调用该函数，不 patch 门面属性）；``_handle_dashboard`` 的 ``create_app`` 与
``get_path``、``_handle_install_hooks`` 的 ``install_pre_push_hook``、
``_handle_learn`` 的 ``analyze_project``/``format_analysis`` 与
``_handle_db_maintain`` 的 ``CheckStore``/``get_path`` 均为函数内导入的源模块
属性 patch，函数内导入语句逐字保留即可到达；``_handle_docs_validate`` 的
``subprocess.run`` 经 ``patch.object(mr.subprocess, "run")`` 替换，``subprocess``
为标准库模块对象，子模块 ``import subprocess`` 与门面共用同一 ``sys.modules``
对象，替换天然到达。注释中文语义保全。
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from contextlib import suppress
from pathlib import Path


def _handle_install_hooks(args: argparse.Namespace) -> int:
    """Handle install-hooks command."""
    if args.pre_push:
        from tools.scripts.hooks.pre_push import install_pre_push_hook

        success = install_pre_push_hook()
        return 0 if success else 1
    if args.pre_commit:
        print("Pre-commit hook installation not yet implemented")
        return 1
    print("Specify --pre-push or --pre-commit")
    return 1


def _handle_learn(args: argparse.Namespace) -> int:
    """Handle learn command."""
    from tools.scripts.rules_engine.ai_rules_generator import (
        analyze_project,
        format_analysis,
    )

    result = analyze_project(args.project_path)
    print(format_analysis(result, format=args.format))
    if args.output:
        import yaml

        args.output.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w") as f:
            yaml.dump(result["rules"], f, default_flow_style=False, allow_unicode=True)
        print(f"\nRules written to {args.output}")
    return 0


def _handle_db_maintain(args: argparse.Namespace) -> int:
    """统一存储维护：裁剪运行历史（E 项保留策略）并回收空间。"""
    from tools.scripts.app_config import get_path
    from tools.scripts.rules_engine.store import CheckStore

    db_path = getattr(args, "db", None) or str(get_path("trend_db", Path("adg_quality.db")))
    retention = int(getattr(args, "retention_days", 90))
    try:
        store = CheckStore(db_path)
    except Exception as exc:  # noqa: BLE001 - 存储打不开属用户可见故障，必须报错并返回非零
        print(f"❌ 无法打开统一存储 {db_path}: {exc}")
        return 1

    try:
        deleted = store.prune_history(retention_days=retention)
        stats = store.cache_hit_rate()
        print(f"✅ 运行历史裁剪完成: 删除 {deleted} 条运行记录 (保留窗口 {retention} 天)")
        print(f"   当前缓存文件数: {stats['cached_files']}")
        return 0
    finally:
        _close_store_quietly(store)


def _close_store_quietly(store: object) -> None:
    """静默关闭 CheckStore 连接（维护命令收尾用）。"""
    close = getattr(store, "close", None)
    if callable(close):
        with suppress(Exception):  # noqa: BLE001 - 关闭连接失败属收尾清理，不得掩盖主流程返回值
            close()


def _handle_dashboard(args: argparse.Namespace) -> int:
    """Handle dashboard command."""
    import uvicorn

    from tools.scripts.app_config import get_path
    from tools.scripts.rules_engine.dashboard import create_app

    db_path = getattr(args, "db", None) or str(get_path("trend_db", Path("adg_quality.db")))
    app = create_app(db_path)
    print(f"Starting ADG Quality Dashboard at http://0.0.0.0:{args.port}")  # nosec - dev only
    uvicorn.run(app, host="0.0.0.0", port=args.port)  # nosec - dev only
    return 0


def _handle_docs_validate(args: argparse.Namespace) -> int:
    """治理文档验证统一入口：validate/check-index/sync-refs/full。"""
    action = getattr(args, "action2", "validate")
    result = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[3] / ".jcode" / "scripts" / "governance-docs-validator.py"),
            action,
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    return result.returncode
