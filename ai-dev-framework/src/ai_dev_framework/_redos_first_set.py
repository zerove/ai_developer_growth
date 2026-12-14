"""ReDoS 首字符集相关函数（从 ``redos.py`` 门面拆出，函数体逐字迁移）。

安全约束：本子模块**不**重复初始化 ``re`` 私有解析器常量。``_sre_constants``
与 ``_REPEAT_OPS`` 的唯一初始化序列保留在门面 ``redos.py``（含安全警告注释），
本模块所需常量一律由门面以参数传入，禁止在此自建第二份副本（否则
``_REPEAT_OPS`` 恒空会导致分析器静默失明，即 fail-open）。
"""

from __future__ import annotations

import string
from collections.abc import Iterator
from typing import Any


def _token_first_set(
    data: list[Any], idx: int, _sre_constants: Any, repeat_ops: frozenset[Any]
) -> tuple[int, set[str]] | None:
    """data[idx] 这单个 token 的首字符集。

    对可空量词 ([a-z0-9]*) 同样返回其体部字符集: 歧义与否取决于内层量词能否吃掉
    后继强制字符, 而非该位置的首字符。若对可空量词返回 None,
    ``([a-z][a-z0-9]*\\.)*`` 这类安全惯用法会被保守误判。
    """
    op, av = data[idx]
    if op is _sre_constants.LITERAL:
        return (_FS_POS, {chr(av)})
    if op is _sre_constants.IN:
        return _in_first_set(av, _sre_constants)
    if op is _sre_constants.SUBPATTERN:
        return _first_set(av[3], _sre_constants)
    if op in repeat_ops:
        return _first_set(av[2], _sre_constants)
    if op is _sre_constants.BRANCH:
        union: set[str] = set()
        for branch in av[1]:
            got = _first_set(branch, _sre_constants)
            if got is None:
                return None
            if got[0] == _FS_NEG:
                return (_FS_NEG, set())
            union |= got[1]
        return (_FS_POS, union)
    return None


def _iter_branches(seq: Any, _sre_constants: Any, repeat_ops: frozenset[Any]) -> Iterator[list[Any]]:
    """逐个产出 seq 子树中的 BRANCH 备选列表。"""
    for op, av in seq.data:
        if op is _sre_constants.BRANCH:
            yield av[1]
            for branch in av[1]:
                yield from _iter_branches(branch, _sre_constants, repeat_ops)
        elif op in repeat_ops:
            yield from _iter_branches(av[2], _sre_constants, repeat_ops)
        elif op is _sre_constants.SUBPATTERN:
            yield from _iter_branches(av[3], _sre_constants, repeat_ops)


def _literal_of(seq: Any, _sre_constants: Any) -> str | None:
    """分支是否为纯字面量串; 含字符类/组/量词时返回 None。"""
    out: list[str] = []
    for op, av in seq.data:
        if op is _sre_constants.LITERAL:
            out.append(chr(av))
        elif op is not _sre_constants.AT:
            return None
    return "".join(out)


_FS_POS = 0  # 首字符集是正向枚举

_FS_NEG = 1  # 首字符集是补集 (chars 为被排除的字符)

_CATEGORY_CHARS: dict[str, tuple[int, set[str]]] = {
    "CATEGORY_WORD": (_FS_POS, set(string.ascii_letters + string.digits + "_")),
    "CATEGORY_NOT_WORD": (_FS_NEG, set(string.ascii_letters + string.digits + "_")),
    "CATEGORY_DIGIT": (_FS_POS, set(string.digits)),
    "CATEGORY_NOT_DIGIT": (_FS_NEG, set(string.digits)),
    "CATEGORY_SPACE": (_FS_POS, set(" \t\n\r\f\v")),
    "CATEGORY_NOT_SPACE": (_FS_NEG, set(" \t\n\r\f\v")),
}


def _in_first_set(items: list[Any], _sre_constants: Any) -> tuple[int, set[str]] | None:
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


def _first_set(seq: Any, _sre_constants: Any) -> tuple[int, set[str]] | None:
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
            return _in_first_set(av, _sre_constants)
        if op is _sre_constants.ANY:
            return (_FS_NEG, {"\n"})
        if op is _sre_constants.ANY_ALL:
            return (_FS_NEG, set())
        if op is _sre_constants.SUBPATTERN:
            return _first_set(av[3], _sre_constants)
        if op is _sre_constants.BRANCH:
            union: set[str] = set()
            for branch in av[1]:
                got = _first_set(branch, _sre_constants)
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
