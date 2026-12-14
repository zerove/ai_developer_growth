"""ADR-073 跨进程仓库锁的确定性证据。

此前只有 ``-n 8`` 压测下的偶发失败/残留 canary 作为证据，无法稳定复现。
这里用独立子进程 + 显式握手构造两种必须成立的行为：

1. 写者持有 ``LOCK_EX`` 时，读者获取 ``LOCK_SH`` 必须阻塞；写者释放后
   读者必须能立即获得（证明阻塞来自锁，而不是子进程根本没跑）。
2. 读者之间共享 ``LOCK_SH``，不应互相串行化。

锁路径通过 ``ADG_TEST_LOCK_PATH`` 指向 ``tmp_path``，避免与生产全局锁
（``tempfile.gettempdir()/REPO_MUTATION_LOCK``）争用。
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import acquire_repo_mutation_lock, acquire_repo_read_lock

pytestmark = pytest.mark.slow

TESTS_DIR = Path(__file__).resolve().parent

#: 子进程：先插入 tests 目录，再用真实 helper 获取共享锁并落盘标记。
_CHILD_READER = """
import sys


sys.path.insert(0, sys.argv[1])

from conftest import acquire_repo_read_lock

with acquire_repo_read_lock():
    with open(sys.argv[2], "w", encoding="utf-8") as handle:
        handle.write("acquired")
"""


def _start_reader(lock_path: Path, marker: Path) -> subprocess.Popen[str]:
    env = {**os.environ, "ADG_TEST_LOCK_PATH": str(lock_path)}
    return subprocess.Popen(
        [sys.executable, "-c", _CHILD_READER, str(TESTS_DIR), str(marker)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _stop(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=10)


def test_writer_blocks_reader_until_release(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """写者持锁期间读者不得拿到共享锁；释放后必须拿到。"""
    lock_path = tmp_path / "repo.lock"
    marker = tmp_path / "reader-acquired"
    monkeypatch.setenv("ADG_TEST_LOCK_PATH", str(lock_path))

    with acquire_repo_mutation_lock():
        proc = _start_reader(lock_path, marker)
        try:
            # 给子进程充足时间走到 flock；若锁语义正确，它只能阻塞在这里。
            time.sleep(1.0)
            assert proc.poll() is None, "读者在写者持锁期间退出（未阻塞）"
            assert not marker.exists(), "读者在写者持锁期间拿到了共享锁"
        except BaseException:
            _stop(proc)
            raise

    try:
        proc.wait(timeout=10)
    finally:
        _stop(proc)
    assert proc.returncode == 0, proc.stderr.read()
    assert marker.read_text(encoding="utf-8") == "acquired"


def test_readers_share_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """父进程持共享锁时，另一个读者进程也必须能立即拿到共享锁。"""
    lock_path = tmp_path / "repo.lock"
    marker = tmp_path / "reader-acquired"
    monkeypatch.setenv("ADG_TEST_LOCK_PATH", str(lock_path))

    with acquire_repo_read_lock():
        proc = _start_reader(lock_path, marker)
        try:
            proc.wait(timeout=10)
        finally:
            _stop(proc)
        assert proc.returncode == 0, proc.stderr.read()
        assert marker.read_text(encoding="utf-8") == "acquired"
