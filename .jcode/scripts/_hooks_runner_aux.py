"""hooks_runner 辅助入口: scheduled 委托派发与 hooks 列表。

自 hooks_runner.py 拆出 (AI Quality Gate 结构限额: 文件 <=300 行、
函数 <=50 行)。``hooks_runner._run_scheduled_via_dispatch`` 与
``hooks_runner.list_hooks`` 保留为转发导入, 既有调用方不变。
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from typing import Any

from _common import get_project_root, print_check, print_section


def _default_loader() -> Callable[[], dict[str, Any]]:
    """延迟导入真实加载器（断环）: hooks_runner 顶层转发导入本模块。

    按 __file__ 所在约定目录以 importlib.util.spec_from_file_location
    直加载同目录的 hooks_runner.py —— 不能用普通 ``import hooks_runner``:
    pytest 进程 sys.path 中 tools/scripts 在先, 会装到工具侧同名模块
    (无 load_hooks_config), 子进程入口亦然。_load 式直加载绕开命名冲突。
    """
    import importlib.util
    from pathlib import Path

    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("jcode_hooks_engine_aux", here / "hooks_runner.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.load_hooks_config


def _run_scheduled_via_dispatch() -> int:
    """委托 scheduled_dispatch 执行到期任务 (见 run_event_hooks 说明).

    经子进程调用其 CLI 入口而非同进程 import: dispatch 的状态文件
    读写与并发防重跑由它自己负责, 子进程边界保持与 systemd timer
    调用完全一致的路径。返回失败条目数, 与 dispatch 退出码同义。
    """
    from pathlib import Path

    script = Path(__file__).resolve().parent / "scheduled_dispatch.py"
    # exit code 即失败计数 (dispatch 返回 failed 计数并以之退出)。
    result = subprocess.run(
        [sys.executable, str(script), "--due-now"],
        capture_output=True,
        text=True,
        cwd=get_project_root(),
        timeout=300,
    )
    print_check("scheduled 调度 (委托 scheduled_dispatch)", result.returncode == 0, result.stdout + result.stderr)
    return result.returncode


def list_hooks(config_loader: Callable[[], dict[str, Any]] | None = None) -> None:
    """列出所有 hooks 配置。

    config_loader 默认延迟导入 hooks_runner.load_hooks_config（断环）;
    测试可注入指向临时根的加载器, 配置仍走真实文件读写。
    """
    loader: Callable[[], dict[str, Any]] = config_loader if config_loader is not None else _default_loader()

    config = loader()
    hooks = config.get("hooks", {})

    # 强制确保 hooks 是字典
    if isinstance(hooks, list):
        print("⚠️  警告: hooks 配置格式为列表，正在使用向后兼容逻辑。")
        hooks = {"on_commit": hooks, "on_pr": hooks, "on_merge": hooks, "scheduled": hooks}

    print_section("jcode Hooks 配置")
    for event, hook_list in hooks.items():
        print(f"\n📌 {event}:")
        for hook in hook_list:
            status = "✅" if hook.get("enabled", True) else "⏸️"
            cmd = hook.get("command", f"{hook.get('skill')}/{hook.get('action')}")
            cond = hook.get("condition", "")
            print(f"  {status} {hook['name']}: {cmd}")
            if cond:
                print(f"     条件: {cond}")
