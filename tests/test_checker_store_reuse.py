"""check_directory 存储注入复用回归测试。

锁定语义：
- 未注入（store=None）：行为与现行逐字一致（含建库失败降级、stats 口径）。
- 注入已初始化 store + rules_hash：跳过 CheckStore 构造与签名计算，
  同一 store 对象跨多次调用复用；stats.cache_initialized=True。
- 冲突语义（既定）：use_cache=False 是总开关，注入此时被忽略
  （不静默启用缓存），stats 与未注入时逐字一致
  （cache_initialized=False、cache_hits/misses=None、cache_reason=cache_disabled）。
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from tools.scripts.rules_engine.checker import _init_cache_store, check_directory
from tools.scripts.rules_engine.store import CheckStore, compute_rules_signature


def _seed(tmp_path: Path, n: int = 3) -> Path:
    src = tmp_path / "src"
    src.mkdir()
    for i in range(n):
        (src / f"f{i}.py").write_text("x = 1\n")
    return src


class _CountingStore:
    """包装真实 CheckStore，计数构造次数（打桩断言注入路径不新建库）。"""

    count = 0
    real: type

    def __new__(cls, *args, **kwargs):
        cls.count += 1
        return super().__new__(cls)


def _counting_ctor(real):
    """返回计数包装类：每次构造计数 +1 后转发真实类。"""

    class _Wrapper(real):  # type: ignore[valid-type, misc]
        def __init__(self, *args, **kwargs):
            _CountingStore.count += 1
            super().__init__(*args, **kwargs)

    return _Wrapper


class TestInitCacheStoreReuse:
    """_init_cache_store 注入参数层。"""

    def test_injected_store_returned_without_construction(self, tmp_path: Path) -> None:
        """注入 store+hash：原样返回同一对象，不构造新库。"""
        store = CheckStore(tmp_path / "c.db")
        try:
            rules_hash = compute_rules_signature()
            with patch("tools.scripts.rules_engine.store.CheckStore", _counting_ctor(CheckStore)) as _:
                _CountingStore.count = 0
                got_store, got_hash = _init_cache_store(True, tmp_path / "other.db", store=store, rules_hash=rules_hash)
            assert got_store is store
            assert got_hash == rules_hash
            assert _CountingStore.count == 0
        finally:
            if hasattr(store, "close"):
                store.close()

    def test_disabled_ignores_injection(self, tmp_path: Path) -> None:
        """use_cache=False + 注入：忽略注入，返回 (None, "")（总开关语义）。"""
        store = CheckStore(tmp_path / "c.db")
        try:
            got_store, got_hash = _init_cache_store(False, tmp_path / "c.db", store=store, rules_hash="abc")
            assert got_store is None
            assert got_hash == ""
        finally:
            if hasattr(store, "close"):
                store.close()

    def test_hash_only_injection_computes_when_store_missing(self, tmp_path: Path) -> None:
        """只注入 rules_hash 不注入 store：仍建库，hash 取注入值不重算。"""
        sentinel = "injected-hash"
        with patch("tools.scripts.rules_engine.store.CheckStore", _counting_ctor(CheckStore)) as _:
            _CountingStore.count = 0
            store, rules_hash = _init_cache_store(True, tmp_path / "c.db", rules_hash=sentinel)
        try:
            assert store is not None
            assert rules_hash == sentinel
            assert _CountingStore.count == 1
        finally:
            if store is not None and hasattr(store, "close"):
                store.close()


class TestCheckDirectoryStoreReuse:
    """check_directory 注入端到端（串行路径 jobs=1，不启真实进程）。"""

    def test_injected_path_never_constructs(self, tmp_path: Path) -> None:
        """注入路径两次调用：构造计数 0，stats 命中与复用正确。"""
        src = _seed(tmp_path)
        db = tmp_path / "c.db"
        store = CheckStore(db)
        try:
            rules_hash = compute_rules_signature()
            stats1: dict = {}
            stats2: dict = {}
            with patch("tools.scripts.rules_engine.store.CheckStore", _counting_ctor(CheckStore)):
                _CountingStore.count = 0
                check_directory(
                    src, jobs=1, run_linters=False, use_cache=True, stats=stats1, store=store, rules_hash=rules_hash
                )
                check_directory(
                    src, jobs=1, run_linters=False, use_cache=True, stats=stats2, store=store, rules_hash=rules_hash
                )
            assert _CountingStore.count == 0
            assert stats1["cache_initialized"] is True
            assert stats2["cache_initialized"] is True
            assert stats2["cache_hits"] == 3
        finally:
            if hasattr(store, "close"):
                store.close()

    def test_uninjected_path_constructs_each_time(self, tmp_path: Path) -> None:
        """未注入路径行为不变：每次调用各建一库，第二次命中缓存。"""
        src = _seed(tmp_path)
        db = tmp_path / "c.db"
        stats2: dict = {}
        with patch("tools.scripts.rules_engine.store.CheckStore", _counting_ctor(CheckStore)):
            _CountingStore.count = 0
            check_directory(src, jobs=1, run_linters=False, use_cache=True, db_path=db)
            check_directory(src, jobs=1, run_linters=False, use_cache=True, db_path=db, stats=stats2)
        assert _CountingStore.count == 2
        assert stats2["cache_initialized"] is True
        assert stats2["cache_hits"] == 3

    def test_uninjected_init_failure_degrades(self, tmp_path: Path) -> None:
        """未注入且建库失败：降级 store=None，stats.cache_initialized=False，结果仍返回。"""
        src = _seed(tmp_path)
        stats: dict = {}
        with patch("tools.scripts.rules_engine.store.CheckStore", side_effect=OSError("disk full")):
            results = check_directory(
                src, jobs=1, run_linters=False, use_cache=True, db_path=tmp_path / "c.db", stats=stats
            )
        assert stats["cache_initialized"] is False
        assert {Path(r.file).name for r in results} == {"f0.py", "f1.py", "f2.py"}

    def test_disabled_with_injection_ignores_store(self, tmp_path: Path) -> None:
        """use_cache=False + 注入：总开关关闭，注入被忽略（stats 与未注入逐字一致）。"""
        src = _seed(tmp_path)
        store = CheckStore(tmp_path / "c.db")
        try:
            stats: dict = {}
            results = check_directory(
                src,
                jobs=1,
                run_linters=False,
                use_cache=False,
                stats=stats,
                store=store,
                rules_hash=compute_rules_signature(),
            )
            assert stats["use_cache"] is False
            assert stats["cache_initialized"] is False
            assert stats["cache_hits"] is None
            assert stats["cache_misses"] is None
            assert stats["cache_reason"] == "cache_disabled"
            assert {Path(r.file).name for r in results} == {"f0.py", "f1.py", "f2.py"}
        finally:
            if hasattr(store, "close"):
                store.close()
