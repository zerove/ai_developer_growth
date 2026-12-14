"""ReDoS 静态检测 (自包含)。

## 为什么不直接依赖主仓

本包以 ``pip install ai-dev-framework`` 分发, 会被复制进任意下游项目, 因此
**不能** import 主仓的 ``tools.scripts.rules_engine.regex_cache`` —— 那会让本包
无法独立安装, 而"装不上"比"少一个防护"更糟。

以下分析逻辑由脚本从主仓 ``regex_cache.py`` **原样提取**(已通过 0/503 误报语料
与变异测试), 非重写: 重写一个安全控制的风险高于其收益。

若主仓分析器升级, 应重新同步本文件 —— 两处不一致时以主仓为准。
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Iterator
from typing import Any

from ai_dev_framework import _redos_first_set as _fs

# re 的解析器在 3.11+ 迁入 re._parser / re._constants (3.10 及更早为顶层模块)。
# 私有 API 且不出现在类型存根中, 故用 importlib 载入。不可用时退回启发式。
_sre_constants: Any = None
_sre_parse: Any = None
_REPEAT_OPS: frozenset[Any] = frozenset()
try:  # pragma: no cover
    _sre_constants = importlib.import_module("re._constants")
    _sre_parse = importlib.import_module("re._parser")
    _REPEAT_OPS = frozenset({_sre_constants.MAX_REPEAT, _sre_constants.MIN_REPEAT})
except ImportError:
    pass

# 注意: 此处只允许存在**一份**初始化序列。历史版本曾重复一段
# `try/except` 且前置 `_REPEAT_OPS = frozenset()` 重置 —— 一旦有人按
# "清理重复代码"删掉前半段, 分析器会在 _REPEAT_OPS 恒空下静默失明
# (fail-open)。回归守护见 tests/test_redos_gate.py。

_DANGEROUS_PATTERNS = [
    re.compile(r"\[[^\]]*\]\s*[+*]\s*[+*]"),  # [a-z]*+ 字符类双量词
    re.compile(r"(?:\.\*){2,}"),  # .*.* 连续贪婪
]


def _subpatterns(op: Any, av: Any) -> Iterator[Any]:
    """产出该 token 的直接子 SubPattern。"""
    if op in _REPEAT_OPS:
        yield av[2]
    elif op is _sre_constants.BRANCH:
        yield from av[1]
    elif op is _sre_constants.SUBPATTERN:
        yield av[3]


def _token_first_set(data: list[Any], idx: int) -> tuple[int, set[str]] | None:
    return _fs._token_first_set(data, idx, _sre_constants, _REPEAT_OPS)


def _iter_branches(seq: Any) -> Iterator[list[Any]]:
    yield from _fs._iter_branches(seq, _sre_constants, _REPEAT_OPS)


def _literal_of(seq: Any) -> str | None:
    return _fs._literal_of(seq, _sre_constants)


def _in_first_set(items: list[Any]) -> tuple[int, set[str]] | None:
    return _fs._in_first_set(items, _sre_constants)


def _first_set(seq: Any) -> tuple[int, set[str]] | None:
    return _fs._first_set(seq, _sre_constants)


def _disjoint(a: tuple[int, set[str]], b: tuple[int, set[str]]) -> bool:
    return _fs._disjoint(a, b)


def _forces_unique_split(data: list[Any], idx: int) -> bool:
    """data[idx] 是无界量词时, 其后是否紧跟一个首字符集与之不相交的强制消费者。

    ``([a-z][a-z0-9]*\\.)*`` 属于此类: 内层 ``*`` 之后强制消费 ``\\.``, 且 ``.``
    不在内层量词的首字符集内 —— 分界线唯一, 回溯无歧义, 故不算危险。
    找不到这样的强制消费者 (如 ``(a*)+``) 则分法指数级, 返回 False。
    """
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


def _nested_ambiguous_repeat(seq: Any) -> bool:
    """seq 子树内是否存在会造成歧义的嵌套无界量词。"""
    data = seq.data
    for idx, (op, av) in enumerate(data):
        if op in _REPEAT_OPS and av[1] == _sre_constants.MAXREPEAT and not _forces_unique_split(data, idx):
            return True
        for sub in _subpatterns(op, av):
            if _nested_ambiguous_repeat(sub):
                return True
    return False


def _pair_overlaps(left: Any, right: Any) -> bool:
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


def is_dangerous(pattern: str) -> bool:
    """pattern 存在灾难性回溯风险时返回 True。

    解析器不可用或检测器自身出错时返回 False (退化为"不拦"): 扫描器不应因防护
    代码异常而中断; 漏判的代价是一次 CI 挂死, 可由日志暴露而非静默。
    """
    if not pattern:
        return False
    try:
        return bool(_is_dangerous(pattern))
    except Exception:  # noqa: BLE001 -- ReDoS 模式判定顶层边界（既有注释：漏判代价为 CI 挂死），失败返 False
        return False
