"""多 Agent 队列 `_append_task` 的跨进程并发 / 原子 / 不吞异常回归。

对应 ADR-073（受控文件跨进程互斥）/ ADR-074/076/078（不丢结果）/
ADR-075（原子写）。用子进程验证真正的**跨进程**锁，而非仅线程。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / ".jcode" / "scripts" / "multi-agent-orch.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("multi_agent_orch_skill", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_ORCH = _load_module()


def _append_in_subprocess(queue_path: Path, task_id: str) -> None:
    """在独立子进程里调用 `_append_task`，验证跨进程文件锁。"""
    code = (
        "import importlib.util, sys\n"
        "from pathlib import Path\n"
        "spec = importlib.util.spec_from_file_location('m', sys.argv[1])\n"
        "m = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(m)\n"
        "m._append_task(Path(sys.argv[2]), {'task_id': sys.argv[3]})\n"
    )
    subprocess.run(
        [sys.executable, "-c", code, str(SCRIPT), str(queue_path), task_id],
        check=True,
        cwd=REPO_ROOT,
        capture_output=True,
    )


def test_cross_process_concurrent_append_no_lost_updates(tmp_path: Path) -> None:
    queue = tmp_path / "queue.json"
    n = 8
    # 并发启动 N 个独立子进程
    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(lambda i: _append_in_subprocess(queue, f"t{i}"), range(n)))

    data = json.loads(queue.read_text(encoding="utf-8"))
    ids = {t["task_id"] for t in data["tasks"]}
    assert len(data["tasks"]) == n, "跨进程并发丢结果"
    assert ids == {f"t{i}" for i in range(n)}
    # 原子写：不留半成品 tmp；锁文件可存在但不应是队列
    assert not (tmp_path / "queue.json.tmp").exists()
    assert json.loads(queue.read_text(encoding="utf-8"))  # 合法 JSON


def test_append_read_modify_write_keeps_existing(tmp_path: Path) -> None:
    queue = tmp_path / "queue.json"
    _ORCH._append_task(queue, {"task_id": "a"})
    _ORCH._append_task(queue, {"task_id": "b"})
    data = json.loads(queue.read_text(encoding="utf-8"))
    assert [t["task_id"] for t in data["tasks"]] == ["a", "b"]
    assert queue.read_text(encoding="utf-8").endswith("\n")


def test_corrupt_queue_not_swallowed_and_not_clobbered(tmp_path: Path) -> None:
    """损坏队列必须显式失败（不吞异常，ADR-074/078），且不覆盖原内容。"""
    queue = tmp_path / "queue.json"
    queue.write_text("{ not json", encoding="utf-8")
    before = queue.read_text(encoding="utf-8")
    try:
        _ORCH._append_task(queue, {"task_id": "x"})
    except (json.JSONDecodeError, ValueError):
        pass
    else:  # pragma: no cover
        raise AssertionError("损坏队列应抛错，不可静默通过")
    assert queue.read_text(encoding="utf-8") == before, "失败时不得破坏原队列"
