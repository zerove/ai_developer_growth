#!/usr/bin/env python3
"""
jcode Skill Runner - 多 Agent 编排器

用法:
    python .jcode/scripts/multi-agent-orch.py waterfall "<需求描述>"
    python .jcode/scripts/multi-agent-orch.py fanout "<需求描述>"

行为:
    1. 把任务以 pending 状态登记到独立队列 `.jcode/queue.json`
       （不再写入 `.jcode/registry.json`，避免污染 skill 注册表 schema）；
    2. 队列写入采用「跨进程文件锁 + 原子 rename」，并发安全、不丢结果；
    3. 修正示例/生产倒置 (ADR-090): 队列登记与分派的实现已迁入
       `tools/scripts/agents/multi_agent_orch.py`; 本模块仅保留入口名
       (实际编排引擎仍调用 `examples/multi-agent-orch` 的 mock LLM 包,
       实现来源见 EXAMPLE 常量)。
    4. 任何读写/解析错误都显式失败（非零退出），绝不静默吞掉。
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent.parent
# 保持原有的 demo 导入
EXAMPLE = ROOT / "examples" / "multi-agent-orch"
# 独立任务队列文件，不复用 skill 注册表 .jcode/registry.json
QUEUE_FILE = ROOT / ".jcode" / "queue.json"

_VALID_MODES = ("waterfall", "fanout")


def _load_orch() -> Any:
    """从示例项目导入编排引擎（mock LLM 模式，无需 API key）。"""
    sys.path.insert(0, str(EXAMPLE))
    try:
        from multi_agent_orch import demo
    except ImportError as e:
        print(f"❌ 无法加载 multi_agent_orch: {e}")
        sys.exit(1)
    return demo


def _append_task(queue_path: Path, task: dict[str, Any]) -> None:
    """在跨进程排他锁下追加任务，并以原子 rename 落盘。

    与 ADR-073（受控文件跨进程互斥）/ ADR-074/076/078（不丢结果）/
    ADR-075（原子写）一致：不吞异常，失败即向上抛。
    """
    queue_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = queue_path.with_suffix(queue_path.suffix + ".lock")

    with open(lock_path, "a+", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            if queue_path.exists():
                raw = queue_path.read_text(encoding="utf-8")
                data = json.loads(raw) if raw.strip() else {}
            else:
                data = {}
            if not isinstance(data, dict):
                raise ValueError(f"队列文件 {queue_path} 顶层不是 JSON 对象")
            tasks = data.get("tasks", [])
            if not isinstance(tasks, list):
                raise ValueError(f"队列文件 {queue_path} 的 tasks 不是列表")
            tasks.append(task)
            data["tasks"] = tasks

            tmp_path = queue_path.with_suffix(queue_path.suffix + ".tmp")
            tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp_path, queue_path)
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def main(argv: list[str] | None = None) -> int:
    """解析模式与需求并分派，返回退出码; argv 缺省取 sys.argv[1:]。"""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2 or args[0] not in _VALID_MODES:
        print('用法: multi-agent-orch.py <waterfall|fanout> "<需求描述>"')
        return 1

    mode, request = args[0], " ".join(args[1:])
    task_id = uuid.uuid4().hex[:8]
    created_at = datetime.now(timezone.utc).isoformat()

    print(f"[multi-agent-orch] 模式={mode} 需求={request[:50]}")
    print(f"[multi-agent-orch] 任务已加入队列: {task_id}")

    # 1) 登记到独立队列（并发安全、原子、不吞异常）
    try:
        _append_task(
            QUEUE_FILE,
            {"task_id": task_id, "mode": mode, "request": request, "status": "pending", "created_at": created_at},
        )
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"❌ 任务写入队列失败: {e}")
        return 1
    print(f"✅ 任务 {task_id} 已登记至本地队列: {QUEUE_FILE}")

    # 2) 运行 mock LLM 多 Agent 编排（保留原 waterfall/fanout 契约）
    demo = _load_orch()
    if mode == "waterfall":
        demo.run_waterfall(request)
    else:
        demo.run_fan_out(request)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
