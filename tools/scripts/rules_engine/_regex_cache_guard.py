"""regex_cache 危险判定与缓存守卫（ADR-129 拆分真源）。函数体逐字迁移。

guard_pattern 经门面 logger 解析保替身面（test_redos_guard monkeypatch 门面 logger）。
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from ._regex_cache_analysis import (
    _CACHE_MAX_SIZE,
    _COMPILED_CACHE,
    _DANGEROUS_PATTERNS,
    _REPEAT_OPS,
    _iter_branches,
    _literal_of,
    _nested_ambiguous_repeat,
    _Opaque,
    _sre_constants,
    _sre_parse,
)
from ._regex_cache_first_set import _disjoint, _first_set
from .logger import logger as _orig_logger


def _pair_overlaps(left: _Opaque, right: _Opaque) -> bool:
    """两个分支是否会在同一起点上让引擎反复回溯。"""
    lit_left, lit_right = _literal_of(left), _literal_of(right)
    if lit_left is not None and lit_right is not None:
        if lit_left == lit_right:
            return True
        shorter, longer = sorted((lit_left, lit_right), key=len)
        return longer.startswith(shorter)
    first_left, first_right = _first_set(left), _first_set(right)
    if first_left is None or first_right is None:
        return True
    return not _disjoint(first_left, first_right)


def _branches_overlap(branches: list[Any]) -> bool:
    return any(
        _pair_overlaps(branches[i], branches[j]) for i in range(len(branches)) for j in range(i + 1, len(branches))
    )


def _analyze_dangerous(pattern: str) -> bool:
    """静态分析: 判定是否存在指数级回溯结构。

    两类可判定结构:
    1. 嵌套无界量词 —— 无界量词内再套无界量词, 如 ``(a+)+``。
    2. 量词下的重叠分支 —— 无界量词包住 BRANCH 且备选不互斥, 重复分支
       ``(x|x)+`` 与前缀重叠分支 ``(a|aa)+`` 同属此类。
    """
    parsed = _sre_parse.parse(pattern)
    for op, av in parsed.data:
        if op not in _REPEAT_OPS or av[1] != _sre_constants.MAXREPEAT:
            continue
        body = av[2]
        if _nested_ambiguous_repeat(body):
            return True
        if any(len(bs) > 1 and _branches_overlap(bs) for bs in _iter_branches(body)):
            return True
    return False


def _is_dangerous(pattern: str) -> bool:
    """检测可能引起灾难性回溯的正则结构。

    主判据是 re._parser 静态分析 —— 字符串层面的启发式无法识别"量词包住
    重叠分支", 旧实现因此漏掉 (a|aa)+$ / (x|x)+ 这类真实挂死模式。
    启发式仅作为补充网保留 (相邻贪婪量词等静态分析不覆盖的形态)。

    不阻断编译，只标记。
    """
    if _sre_parse is not None:
        try:
            if _analyze_dangerous(pattern):
                return True
        except re.error:
            return False
    simplified = pattern.replace(r"\.", ".").replace(r"\+", "+").replace(r"\*", "*")
    return any(danger.search(simplified) for danger in _DANGEROUS_PATTERNS)


def get_compiled(pattern: str, flags: int = 0) -> re.Pattern[str]:
    """Get or compile a regex pattern with caching (LRU).

    Args:
        pattern: Regex pattern string.
        flags: Regex flags (re.MULTILINE, etc.).

    Returns:
        Compiled regex pattern.

    Raises:
        re.error: If pattern is invalid.
    """
    key = f"{pattern}:{flags}"
    compiled = _COMPILED_CACHE.get(key)
    if compiled is not None:
        # LRU: 移到末尾
        _COMPILED_CACHE.move_to_end(key)
        return compiled

    compiled = re.compile(pattern, flags)
    _COMPILED_CACHE[key] = compiled
    if len(_COMPILED_CACHE) > _CACHE_MAX_SIZE:
        # 淘汰最久未用（队首）
        _COMPILED_CACHE.popitem(last=False)
    return compiled


_WARNED_PATTERNS: set[str] = set()


def _facade_logger() -> Any:
    """门面 logger 优先（monkeypatch 替身面），否则真源 logger。"""
    import sys

    facade = sys.modules.get("tools.scripts.rules_engine.regex_cache")
    if facade is not None and hasattr(facade, "logger"):
        return getattr(facade, "logger")
    return _orig_logger


def guard_pattern(pattern: str, context: str = "") -> bool:
    """判定 pattern 是否危险; 危险时**留痕**并返回 True, 调用方须跳过。

    跳过必须留痕: 静默丢弃一条规则与"该文件检查通过"在报告里无法区分,
    这正是 ADR-074/076/078 一系列的 fail-open 形态。

    该函数在"每文件 × 每规则"的热路径上被调用, 故按 pattern 去重日志,
    避免同一条被跳过的规则刷出上千行。
    """
    if not _is_dangerous(pattern):
        return False
    if pattern not in _WARNED_PATTERNS:
        _WARNED_PATTERNS.add(pattern)
        where = f"[{context}] " if context else ""
        _facade_logger().warning(f"跳过疑似灾难性回溯的正则 (该规则本次未被检查): {where}{pattern[:120]}")
    return True


def is_dangerous(pattern: str) -> bool:
    """公开 API: 判断正则是否可能灾难性回溯。

    供调用方在匹配前决策（跳过危险模式或限制重试）。

    Args:
        pattern: 正则表达式字符串。

    Returns:
        True 表示可能危险。
    """
    return get_dangerous(pattern)


def get_dangerous(pattern: str) -> bool:
    """别名: 判断正则是否可能灾难性回溯。

    Args:
        pattern: 正则表达式字符串。

    Returns:
        True 表示可能危险。
    """
    return _is_dangerous(pattern)


def clear_cache() -> None:
    """Clear the compiled regex cache."""
    _COMPILED_CACHE.clear()


def cache_stats() -> dict[str, int]:
    """Get cache statistics."""
    return {
        "cached_patterns": len(_COMPILED_CACHE),
        "memory_estimate_bytes": sum(len(p.pattern.encode()) for p in _COMPILED_CACHE.values()),
    }


def iter_cached() -> Iterator[tuple[str, object]]:
    """迭代缓存中的 (pattern, flags) 键（供测试/诊断）。

    修复 (ADR-028): 当 flags=re.MULTILINE 等 RegexFlag 时, str(flags) 为
    're.MULTILINE' 等非数字字符串, 旧版 int() 抛 ValueError. 改为兼容
    str (失败则返回原值)。返回类型由 int 扩展为 int | str。
    """
    for key in _COMPILED_CACHE:
        pattern, _, flags_str = key.rpartition(":")
        try:
            flags_value: int | str = int(flags_str)
        except ValueError:
            flags_value = flags_str
        yield pattern, flags_value


def scan_dangerous_patterns(patterns: list[str]) -> list[tuple[str, bool]]:
    """批量扫描多个正则，返回 (pattern, is_dangerous) 列表。

    Args:
        patterns: 正则表达式列表。

    Returns:
        每个模式的危险标记列表。
    """
    return [(p, _is_dangerous(p)) for p in patterns]
