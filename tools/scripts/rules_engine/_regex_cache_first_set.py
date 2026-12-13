"""regex_cache 首字符集计算（ADR-129 拆分真源）。函数体逐字迁移。"""

from __future__ import annotations

import string
from typing import Any

from ._regex_cache_analysis import _FS_NEG, _FS_POS, _Opaque, _sre_constants

# `\w` / `\d` / `\s` 简写展开。**必须支持**: 真实规则里 `\w+` 极常见, 若不展开
# 则 _in_first_set 返回 None, _forces_unique_split 一律保守判危险 —— 实测这会把
# `@\w+(?:\.\w+)*\.ignore` (装饰器命名规则) 误判, 静默禁用整条命名检查。
# 取 ASCII 近似: 对"两个首字符集是否可能相交"而言足够, 且 ASCII 下确定不属于
# 该集合的字符 (如 '.') 在 Unicode 语义下同样不属于。
_CATEGORY_CHARS: dict[str, tuple[int, set[str]]] = {
    "CATEGORY_WORD": (_FS_POS, set(string.ascii_letters + string.digits + "_")),
    "CATEGORY_NOT_WORD": (_FS_NEG, set(string.ascii_letters + string.digits + "_")),
    "CATEGORY_DIGIT": (_FS_POS, set(string.digits)),
    "CATEGORY_NOT_DIGIT": (_FS_NEG, set(string.digits)),
    "CATEGORY_SPACE": (_FS_POS, set(" \t\n\r\f\v")),
    "CATEGORY_NOT_SPACE": (_FS_NEG, set(" \t\n\r\f\v")),
}


def _in_first_set(items: list[Any]) -> tuple[int, set[str]] | None:
    """把 IN 内的 LITERAL/RANGE 解析为首字符集; 含类别简写时返回 None。

    取反类 ([^()]) 必须返回补集而非 None —— 一律返回 None 会把
    ``(?:[^()]|\\([^()]*\\))*`` 这类真实规则误判为危险; 该误判实测直接导致
    ts-no-op-test 规则被静默丢弃 (由 test_validate_language_rules 捕获)。
    """
    out: set[str] = set()
    negated = False
    saw_pos_cat = False
    saw_neg_cat = False
    for op, av in items:
        if op is _sre_constants.LITERAL:
            out.add(chr(av))
        elif op is _sre_constants.RANGE:
            lo, hi = av
            if hi - lo > 256:
                return None
            out.update(chr(c) for c in range(lo, hi + 1))
        elif op is _sre_constants.NEGATE:
            negated = True
        elif op is _sre_constants.CATEGORY:
            # op 是统一的 CATEGORY, 具体类别在 av 里 (如 CATEGORY_WORD)
            key = getattr(av, "name", "")
            if key not in _CATEGORY_CHARS:
                return None
            kind, chars = _CATEGORY_CHARS[key]
            if kind == _FS_POS:
                saw_pos_cat = True
                out |= chars
            else:
                saw_neg_cat = True
                negated = True
                out |= chars
        else:
            return None
    if saw_pos_cat and saw_neg_cat:
        # [\w\W] 之类同时含正反类别, 语义是全集; 无法静态判定, 交由保守路径处理
        return None
    if negated:
        return (_FS_NEG, out) if out else None
    return (_FS_POS, out) if out else None


def _first_set(seq: _Opaque) -> tuple[int, set[str]] | None:
    """分支可能的首字符集; 无法静态确定时返回 None (保守视为会重叠)。

    ``.`` (非 DOTALL) 是除换行外的补集 —— 这一点决定 ``.*\\n`` 的分界是否唯一。
    早先当作"未知"处理, 会把 ``(?:.*\\n){2,}`` 一类安全模式误判为危险。
    """
    for op, av in seq.data:
        if op is _sre_constants.LITERAL:
            return (_FS_POS, {chr(av)})
        if op is _sre_constants.AT:
            continue
        if op is _sre_constants.IN:
            return _in_first_set(av)
        if op is _sre_constants.ANY:
            return (_FS_NEG, {"\n"})
        if op is _sre_constants.ANY_ALL:
            return (_FS_NEG, set())
        if op is _sre_constants.SUBPATTERN:
            return _first_set(av[3])
        if op is _sre_constants.BRANCH:
            union: set[str] = set()
            for branch in av[1]:
                got = _first_set(branch)
                if got is None:
                    return None
                if got[0] == _FS_NEG:
                    return (_FS_NEG, set())
                union |= got[1]
            return (_FS_POS, union)
        return None
    return None


def _disjoint(a: tuple[int, set[str]], b: tuple[int, set[str]]) -> bool:
    """两个首字符集是否不可能相交。

    补集之间无法廉价判定覆盖全集, 一律视为相交 (保守方向)。
    """
    if a[0] == _FS_POS and b[0] == _FS_POS:
        return not a[1] & b[1]
    if a[0] == _FS_POS:
        return a[1] <= b[1]  # 正集完全落在对方的排除集内
    if b[0] == _FS_POS:
        return b[1] <= a[1]
    return False
