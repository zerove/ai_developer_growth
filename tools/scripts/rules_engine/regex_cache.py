"""Compiled regex cache for performance optimization.

Avoids re-compiling regex patterns on every file check.

包含:
- LRU 大小限制（防止缓存无界增长）
- 灾难性回溯危险模式检测（防止正则卡死检查进程）

ADR-129 门面：本模块仅再导出各 _regex_cache_* 子模块真源符号与原顶层
供应商符号；guard_pattern 活属性绑定在此（_auto_fix_regex._resolve_guard
读门面 guard_pattern），logger 活属性供 test_redos_guard monkeypatch，
guard_pattern 内经门面解析 logger。
"""

from __future__ import annotations

import importlib
import re
import string
from collections import OrderedDict
from collections.abc import Iterator
from typing import Any, TypeAlias

from tools.scripts.rules_engine._regex_cache_analysis import (
    _CACHE_MAX_SIZE as _CACHE_MAX_SIZE,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    _COMPILED_CACHE as _COMPILED_CACHE,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    _DANGEROUS_PATTERNS as _DANGEROUS_PATTERNS,
)
from tools.scripts.rules_engine._regex_cache_analysis import _FS_NEG as _FS_NEG
from tools.scripts.rules_engine._regex_cache_analysis import _FS_POS as _FS_POS
from tools.scripts.rules_engine._regex_cache_analysis import (
    _REPEAT_OPS as _REPEAT_OPS,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    RegexSafetyError as RegexSafetyError,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    _forces_unique_split as _forces_unique_split,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    _iter_branches as _iter_branches,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    _literal_of as _literal_of,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    _nested_ambiguous_repeat as _nested_ambiguous_repeat,
)
from tools.scripts.rules_engine._regex_cache_analysis import _Opaque as _Opaque
from tools.scripts.rules_engine._regex_cache_analysis import (
    _sre_constants as _sre_constants,
)
from tools.scripts.rules_engine._regex_cache_analysis import _sre_parse as _sre_parse
from tools.scripts.rules_engine._regex_cache_analysis import (
    _subpatterns as _subpatterns,
)
from tools.scripts.rules_engine._regex_cache_analysis import (
    _token_first_set as _token_first_set,
)
from tools.scripts.rules_engine._regex_cache_first_set import (
    _CATEGORY_CHARS as _CATEGORY_CHARS,
)
from tools.scripts.rules_engine._regex_cache_first_set import (
    _disjoint as _disjoint,
)
from tools.scripts.rules_engine._regex_cache_first_set import (
    _first_set as _first_set,
)
from tools.scripts.rules_engine._regex_cache_first_set import (
    _in_first_set as _in_first_set,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    _WARNED_PATTERNS as _WARNED_PATTERNS,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    _analyze_dangerous as _analyze_dangerous,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    _branches_overlap as _branches_overlap,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    _is_dangerous as _is_dangerous,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    _pair_overlaps as _pair_overlaps,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    cache_stats as cache_stats,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    clear_cache as clear_cache,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    get_compiled as get_compiled,
)
from tools.scripts.rules_engine._regex_cache_guard import (
    get_dangerous as get_dangerous,
)
from tools.scripts.rules_engine._regex_cache_guard import guard_pattern as guard_pattern
from tools.scripts.rules_engine._regex_cache_guard import (
    is_dangerous as is_dangerous,
)
from tools.scripts.rules_engine._regex_cache_guard import iter_cached as iter_cached
from tools.scripts.rules_engine._regex_cache_guard import (
    scan_dangerous_patterns as scan_dangerous_patterns,
)
from tools.scripts.rules_engine.logger import logger as logger

RegexSafetyError.__module__ = __name__

__all__ = [
    "Any",
    "Iterator",
    "OrderedDict",
    "RegexSafetyError",
    "TypeAlias",
    "_CACHE_MAX_SIZE",
    "_CATEGORY_CHARS",
    "_COMPILED_CACHE",
    "_DANGEROUS_PATTERNS",
    "_FS_NEG",
    "_FS_POS",
    "_Opaque",
    "_REPEAT_OPS",
    "_WARNED_PATTERNS",
    "_analyze_dangerous",
    "_branches_overlap",
    "_disjoint",
    "_first_set",
    "_forces_unique_split",
    "_in_first_set",
    "_is_dangerous",
    "_iter_branches",
    "_literal_of",
    "_nested_ambiguous_repeat",
    "_pair_overlaps",
    "_sre_constants",
    "_sre_parse",
    "_subpatterns",
    "_token_first_set",
    "cache_stats",
    "clear_cache",
    "get_compiled",
    "get_dangerous",
    "guard_pattern",
    "importlib",
    "is_dangerous",
    "iter_cached",
    "logger",
    "re",
    "scan_dangerous_patterns",
    "string",
]
