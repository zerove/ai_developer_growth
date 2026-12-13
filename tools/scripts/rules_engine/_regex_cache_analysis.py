"""regex_cache 静态分析状态与危险模式（ADR-129 拆分真源）。

持有 re._parser 私有载入、LRU 缓存本体与启发式危险模式表；函数体逐字迁移。
"""

from __future__ import annotations

import importlib
import re
from collections import OrderedDict
from collections.abc import Iterator
from typing import Any, TypeAlias

# Module-level compiled regex cache (LRU 限制条目数)
_COMPILED_CACHE: OrderedDict[str, re.Pattern[str]] = OrderedDict()
_CACHE_MAX_SIZE = 4096


class RegexSafetyError(ValueError):
    """正则存在灾难性回溯风险时抛出。"""


# re 的解析器在 3.11+ 迁入 re._parser / re._constants (3.10 及更早为顶层模块)。
# 静态分析依赖它把正则拆成语法树, 从而判定"量词包住分支"这类用字符串匹配
# 无法可靠识别的结构。私有 API 且不出现在类型存根中, 故用 importlib 载入
# (直接 from re import _parser 会被 mypy 判 attr-defined, 而抑制指令被禁用)。
# 不可用时退回启发式。
# re._parser 是 CPython 私有 API 且无类型存根, 其语法树节点(opcode/子模式)无法用
# 公开类型标注。集中在此表达"来自 re._parser 的不透明值", 而不是把 Any 散落到每个
# 形参上 —— 后者会让质量门禁反复报警, 淹没真正的新增问题。
_Opaque: TypeAlias = Any

_sre_constants: _Opaque = None
_sre_parse: _Opaque = None
_REPEAT_OPS: frozenset[Any] = frozenset()
try:  # pragma: no cover
    _sre_constants = importlib.import_module("re._constants")
    _sre_parse = importlib.import_module("re._parser")
    _REPEAT_OPS = frozenset({_sre_constants.MAX_REPEAT, _sre_constants.MIN_REPEAT})
except ImportError:
    pass

# 启发式补充网: 静态分析不覆盖的两类形态 ——
#   1. 占有量词 / 字符类上的双量词 ([a-z]*+) ;
#   2. 相邻贪婪量词 (.*.*, 二次方而非指数级)。
# 原先还有一条 "组内含量词" 的嵌套量词正则, 已删除: 静态分析能正确判定嵌套量词,
# 而该正则会把 ([a-z][a-z0-9]*\.)* 这类安全的惯用法误判为危险 (实测 4/467 误报中
# 唯一确凿的误报即来自它)。
_DANGEROUS_PATTERNS = [
    re.compile(r"\[[^\]]*\]\s*[+*]\s*[+*]"),  # [a-z]*+ 字符类双量词
    re.compile(r"(?:\.\*){2,}"),  # .*.* 连续贪婪
]


_FS_POS = 0  # 首字符集是正向枚举
_FS_NEG = 1  # 首字符集是补集 (chars 为被排除的字符)


def _subpatterns(op: _Opaque, av: _Opaque) -> Iterator[_Opaque]:
    """产出该 token 的直接子 SubPattern。"""
    if op in _REPEAT_OPS:
        yield av[2]
    elif op is _sre_constants.BRANCH:
        yield from av[1]
    elif op is _sre_constants.SUBPATTERN:
        yield av[3]


def _token_first_set(data: list[Any], idx: int) -> tuple[int, set[str]] | None:
    """data[idx] 这单个 token 的首字符集。

    对可空量词 ([a-z0-9]*) 同样返回其体部字符集: 歧义与否取决于内层量词能否吃掉
    后继强制字符, 而非该位置的首字符。若对可空量词返回 None,
    ``([a-z][a-z0-9]*\\.)*`` 这类安全惯用法会被保守误判。
    """
    from ._regex_cache_first_set import _first_set, _in_first_set

    op, av = data[idx]
    if op is _sre_constants.LITERAL:
        return (_FS_POS, {chr(av)})
    if op is _sre_constants.IN:
        return _in_first_set(av)
    if op is _sre_constants.SUBPATTERN:
        return _first_set(av[3])
    if op in _REPEAT_OPS:
        return _first_set(av[2])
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


def _forces_unique_split(data: list[Any], idx: int) -> bool:
    """data[idx] 是无界量词时, 其后是否紧跟一个首字符集与之不相交的强制消费者。

    ``([a-z][a-z0-9]*\\.)*`` 属于此类: 内层 ``*`` 之后强制消费 ``\\.``, 且 ``.``
    不在内层量词的首字符集内 —— 分界线唯一, 回溯无歧义, 故不算危险。
    找不到这样的强制消费者 (如 ``(a*)+``) 则分法指数级, 返回 False。
    """
    from ._regex_cache_first_set import _disjoint

    inner_first = _token_first_set(data, idx)
    if inner_first is None:
        return False

    # 后继方向: 紧跟一个与内层量词首字符集不相交的强制消费者, 分界即被钉死
    for j in range(idx + 1, len(data)):
        op, av = data[j]
        if op is _sre_constants.AT:
            continue
        if op in _REPEAT_OPS and av[0] == 0:
            continue
        follower = _token_first_set(data, j)
        if follower is None:
            return False
        return _disjoint(follower, inner_first)

    # 前驱方向: 内层量词若**前面**紧跟一个它吃不掉的强制字符, 同样钉死分界。
    # ``(?:\\.\\w+)*`` 属此类 —— 每次迭代必以 `\\.` 开头, 迭代边界由 `.` 的位置
    # 唯一确定, 不存在歧义。只看后继会把它误判为危险, 进而静默禁用依赖它��规则。
    for j in range(idx - 1, -1, -1):
        op, av = data[j]
        if op is _sre_constants.AT:
            continue
        if op in _REPEAT_OPS and av[0] == 0:
            continue
        preceding = _token_first_set(data, j)
        if preceding is None:
            return False
        return _disjoint(preceding, inner_first)

    return False


def _nested_ambiguous_repeat(seq: _Opaque) -> bool:
    """seq 子树内是否存在会造成歧义的嵌套无界量词。"""
    data = seq.data
    for idx, (op, av) in enumerate(data):
        if op in _REPEAT_OPS and av[1] == _sre_constants.MAXREPEAT and not _forces_unique_split(data, idx):
            return True
        for sub in _subpatterns(op, av):
            if _nested_ambiguous_repeat(sub):
                return True
    return False


def _iter_branches(seq: _Opaque) -> Iterator[list[_Opaque]]:
    """逐个产出 seq 子树中的 BRANCH 备选列表。"""
    for op, av in seq.data:
        if op is _sre_constants.BRANCH:
            yield av[1]
            for branch in av[1]:
                yield from _iter_branches(branch)
        elif op in _REPEAT_OPS:
            yield from _iter_branches(av[2])
        elif op is _sre_constants.SUBPATTERN:
            yield from _iter_branches(av[3])


def _literal_of(seq: _Opaque) -> str | None:
    """分支是否为纯字面量串; 含字符类/组/量词时返回 None。"""
    out: list[str] = []
    for op, av in seq.data:
        if op is _sre_constants.LITERAL:
            out.append(chr(av))
        elif op is not _sre_constants.AT:
            return None
    return "".join(out)
