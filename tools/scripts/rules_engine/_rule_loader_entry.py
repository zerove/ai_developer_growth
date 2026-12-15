"""rule_loader 对外入口（拆分自 rule_loader，见 ADR-099~105 波次）。

``load_rules`` 的内存缓存、磁盘缓存与各加载策略一律经门面解析当前属性，
保住测试对门面 ``_DISK_CACHE_DIR``/``_DISK_CACHE_FILE``/``rules_dir`` 的
patch 面（ADR-075/103）。方法/函数体由 AST 段落逐字搬移，仅调用点改经门面。
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Protocol


class _RuleLoaderFacade(Protocol):
    """入口事务所需门面能力（结构协议替代宽泛 Any，保住 patch 面）。"""

    _RULE_CACHE: dict[str, dict[str, Any]]

    def _rules_hash(self, language: str, framework_dir: Path | None) -> str: ...

    def _snapshot_key(
        self, language: str, framework_dir: Path | None, rules_hash: str, facade: object = None
    ) -> tuple[str, str, str]: ...

    def _snapshot_lookup(self, key: tuple[str, str, str]) -> dict[str, Any] | None: ...

    def _snapshot_store(self, key: tuple[str, str, str], rules: dict[str, Any]) -> None: ...

    def _disk_cache_lock(self, *, shared: bool) -> Iterator[None]: ...

    def _load_disk_cache_locked(self) -> dict[str, Any]: ...

    def _save_disk_cache_locked(self, cache: dict[str, Any]) -> None: ...

    def _load_language_rules_with_fallback(self, language: str, framework_dir: Path) -> dict[str, Any]: ...

    def _load_generated_rules(self, language: str) -> list[Any]: ...

    def _drop_dangerous_patterns(self, result: dict[str, Any]) -> None: ...

    def rules_dir(self) -> Path: ...


def _facade() -> Any:
    """解析当前导入别名下的门面模块（ADR-103 解析器模式）。

    经门面取属性可保住 monkeypatch 面：测试 patch 的是门面模块属性
    （``_DISK_CACHE_DIR``/``rules_dir`` 等），本子模块在调用时读到门面
    当前值。门面缺失时回退本模块（直接导入子模块的场景）。
    """
    return sys.modules.get(f"{__package__}.rule_loader") or sys.modules[__name__]


def _disk_miss_generate(facade: _RuleLoaderFacade, language: str, framework_dir: Path) -> dict[str, Any]:
    """磁盘未命中时的生成段（独占事务内调用，快照长度在此抽出）。"""
    result = facade._load_language_rules_with_fallback(language, framework_dir)
    generated = facade._load_generated_rules(language)
    if generated:
        result.setdefault("anti_patterns", [])
        result["anti_patterns"].extend(generated)
    facade._drop_dangerous_patterns(result)
    return result


def _locked_load_or_generate(
    facade: _RuleLoaderFacade,
    language: str,
    framework_dir: Path | None,
    cache_key: str,
    snapshot_key: tuple[str, str, str],
) -> dict[str, Any]:
    """独占事务体（ADR-075）：double-check 快照、磁盘命中、生成并落盘。"""
    snapshot = facade._snapshot_lookup(snapshot_key)
    if snapshot is not None:
        facade._RULE_CACHE[cache_key] = snapshot
        return snapshot
    disk_cache = facade._load_disk_cache_locked()
    if cache_key in disk_cache:
        facade._RULE_CACHE[cache_key] = disk_cache[cache_key]
        cached: dict[str, Any] = disk_cache[cache_key]
        facade._snapshot_store(snapshot_key, cached)
        return cached
    if framework_dir is None:
        framework_dir = facade.rules_dir()
    result = _disk_miss_generate(facade, language, framework_dir)
    facade._RULE_CACHE[cache_key] = result
    facade._snapshot_store(snapshot_key, result)
    disk_cache[cache_key] = result
    facade._save_disk_cache_locked(disk_cache)
    return result


def load_rules(language: str, framework_dir: Path | None = None) -> dict[str, Any]:
    """Load YAML rules for a given language with caching.

    快照（snapshot）加速路径：内存缓存未命中时先查只读快照
    （``_snapshot_lookup``），命中即深拷贝回填内存并返回——不取独占锁、
    不读整份磁盘缓存、不整文件重写。未命中才进入下方 ADR-075 独占事务；
    事务内命中磁盘或新生成后，经 ``_snapshot_store`` 存入纯净深拷贝，
    后续同键调用走快照。快照键三元组含规范化 framework_dir，故未知
    语言/空哈希/文件缺失的既有回退结果按原键隔离，语义不变。
    """
    facade = _facade()
    rh = facade._rules_hash(language, framework_dir)
    cache_key = f"{language}:{rh}"
    if cache_key in facade._RULE_CACHE:
        return facade._RULE_CACHE[cache_key]

    snapshot_key = facade._snapshot_key(language, framework_dir, rh, facade)
    snapshot = facade._snapshot_lookup(snapshot_key)
    if snapshot is not None:
        facade._RULE_CACHE[cache_key] = snapshot
        return snapshot

    # ADR-075: 磁盘缓存的读-改-写必须**整体**在独占锁内完成。
    #
    # 为何不能在调用点简单包一层锁: 若先 ``_load_disk_cache()``(取锁再放)
    # 再 ``_save_disk_cache()``(再取一次锁), 两次取锁之间另一个进程可以
    # 完整地读写一轮, 于是本进程拿着**陈旧快照**去覆盖, 仍会丢更新。
    # 实测: 只给两个 IO 函数各自加锁后, 60 次并发循环里仍丢 4 次;
    # 改成用一个函数包住整个事务后降到 0 次。
    with facade._disk_cache_lock(shared=False):
        return _locked_load_or_generate(facade, language, framework_dir, cache_key, snapshot_key)


def load_rules_for_language(language: str, framework_dir: Path | None = None) -> dict[str, Any]:
    """Load rules for a language, merging with common security rules.

    Common rules come from common/security.yml (loaded by load_rules()).
    All cross-language rules are consolidated there; this module is the
    single loader for them.
    """
    return _facade().load_rules(language, framework_dir)


def get_language_rules(language: str) -> dict[str, Any]:
    """Get rules for a language (cached)."""
    return _facade().load_rules_for_language(language)
