"""rule_loader 对外入口（拆分自 rule_loader，见 ADR-099~105 波次）。

``load_rules`` 的内存缓存、磁盘缓存与各加载策略一律经门面解析当前属性，
保住测试对门面 ``_DISK_CACHE_DIR``/``_DISK_CACHE_FILE``/``rules_dir`` 的
patch 面（ADR-075/103）。方法/函数体由 AST 段落逐字搬移，仅调用点改经门面。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


def _facade() -> Any:
    """解析当前导入别名下的门面模块（ADR-103 解析器模式）。

    经门面取属性可保住 monkeypatch 面：测试 patch 的是门面模块属性
    （``_DISK_CACHE_DIR``/``rules_dir`` 等），本子模块在调用时读到门面
    当前值。门面缺失时回退本模块（直接导入子模块的场景）。
    """
    return sys.modules.get(f"{__package__}.rule_loader") or sys.modules[__name__]


def load_rules(language: str, framework_dir: Path | None = None) -> dict[str, Any]:
    """Load YAML rules for a given language with caching."""
    # Check in-memory cache
    rh = _facade()._rules_hash(language, framework_dir)
    cache_key = f"{language}:{rh}"
    if cache_key in _facade()._RULE_CACHE:
        return _facade()._RULE_CACHE[cache_key]

    # ADR-075: 磁盘缓存的读-改-写必须**整体**在独占锁内完成。
    #
    # 为何不能在调用点简单包一层锁: 若先 ``_load_disk_cache()``(取锁再放)
    # 再 ``_save_disk_cache()``(再取一次锁), 两次取锁之间另一个进程可以
    # 完整地读写一轮, 于是本进程拿着**陈旧快照**去覆盖, 仍会丢更新。
    # 实测: 只给两个 IO 函数各自加锁后, 60 次并发循环里仍丢 4 次;
    # 改成用一个函数包住整个事务后降到 0 次。
    with _facade()._disk_cache_lock(shared=False):
        disk_cache = _facade()._load_disk_cache_locked()
        if cache_key in disk_cache:
            _facade()._RULE_CACHE[cache_key] = disk_cache[cache_key]
            cached: dict[str, Any] = disk_cache[cache_key]
            return cached

        if framework_dir is None:
            framework_dir = _facade().rules_dir()

        # Load rules with fallback strategies
        result = _facade()._load_language_rules_with_fallback(language, framework_dir)

        # Load generated rules (from /generate-rules skill)
        generated = _facade()._load_generated_rules(language)
        if generated:
            result.setdefault("anti_patterns", [])
            result["anti_patterns"].extend(generated)

        _facade()._drop_dangerous_patterns(result)

        # Cache the result
        _facade()._RULE_CACHE[cache_key] = result

        # Save to disk cache
        disk_cache[cache_key] = result
        _facade()._save_disk_cache_locked(disk_cache)

    return result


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
