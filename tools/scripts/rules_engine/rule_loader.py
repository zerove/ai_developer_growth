"""Rule loading, caching, and merging for language rules (门面).

实现真源按域拆分至同目录子模块（见 ADR-099~105 波次）:
- ``_rule_loader_guard`` 危险模式/ReDoS 闸门与规则 ID 校验 (guard_pattern 调用点真源)
- ``_rule_loader_cache`` 磁盘+内存缓存 (``_RULE_CACHE`` 等真源定义)
- ``_rule_loader_loading`` 生成规则/哈希/common/universal/语言规则加载
- ``_rule_loader_custom`` 自定义规则合并
- ``_rule_loader_domain`` 域规则加载
- ``_rule_loader_entry`` 对外入口 load_rules/load_rules_for_language/get_language_rules

兼容铁律: 本门面显式绑定原全部顶层符号 (``__all__``); 模块级状态只有一份
真源 (门面绑定 = 子模块同一对象); 子模块调用时经门面解析
``_DISK_CACHE_DIR``/``_DISK_CACHE_FILE``/``rules_dir`` 等属性 (ADR-103
解析器模式, 见各子模块 ``_facade``), 故测试对门面属性的 patch/setattr
在任一导入别名 (``rules_engine.rule_loader`` 或
``tools.scripts.rules_engine.rule_loader``) 下均可达 —— 相对导入使子
模块随门面别名各成一份实例, 与原模块的双别名隔离语义一致。
"""

from __future__ import annotations

import sys

from tools.scripts._common import (
    file_hash_full as _file_hash,
)
from tools.scripts._common import (
    load_cache as _load_cache,
)
from tools.scripts._common import (
    merge_anti_patterns as _merge_anti_patterns,
)
from tools.scripts._common import (
    rule_id_prefix as _rule_id_prefix,
)
from tools.scripts._common import (
    rules_dir as rules_dir,
)
from tools.scripts._common import (
    save_cache as _save_cache,
)
from tools.scripts._common import (
    superseded_rule_ids as _superseded_rule_ids,
)
from tools.scripts.rules_engine.logger import logger as logger
from tools.scripts.rules_engine.regex_cache import guard_pattern as guard_pattern

# fcntl 仅 Unix 提供; Windows 上没有该模块 —— 用平台判断而非 try/except:
# mypy 对两种写法给出的结论不同 (try/except 下 fcntl 退化为 Any)。
if sys.platform != "win32":
    import fcntl
else:  # pragma: no cover - Windows 路径
    fcntl = None  # type: ignore[assignment]

from ._rule_loader_cache import _CACHE_DIR_ENV as _CACHE_DIR_ENV
from ._rule_loader_cache import _DEFAULT_DISK_CACHE_DIR as _DEFAULT_DISK_CACHE_DIR
from ._rule_loader_cache import _DISK_CACHE_DIR as _DISK_CACHE_DIR
from ._rule_loader_cache import _DISK_CACHE_FILE as _DISK_CACHE_FILE
from ._rule_loader_cache import _FILE_HASH_CACHE as _FILE_HASH_CACHE
from ._rule_loader_cache import _HAS_FCNTL as _HAS_FCNTL
from ._rule_loader_cache import _RULE_CACHE as _RULE_CACHE
from ._rule_loader_cache import _RULE_SNAPSHOT_CACHE as _RULE_SNAPSHOT_CACHE
from ._rule_loader_cache import _disk_cache_lock as _disk_cache_lock
from ._rule_loader_cache import _load_disk_cache as _load_disk_cache
from ._rule_loader_cache import _load_disk_cache_locked as _load_disk_cache_locked
from ._rule_loader_cache import _save_disk_cache as _save_disk_cache
from ._rule_loader_cache import _save_disk_cache_locked as _save_disk_cache_locked
from ._rule_loader_cache import _snapshot_key as _snapshot_key
from ._rule_loader_cache import _snapshot_lookup as _snapshot_lookup
from ._rule_loader_cache import _snapshot_store as _snapshot_store
from ._rule_loader_custom import _load_single_custom_file as _load_single_custom_file
from ._rule_loader_custom import _merge_dict_or_list_section as _merge_dict_or_list_section
from ._rule_loader_custom import _merge_rules as _merge_rules
from ._rule_loader_custom import load_custom_rules as load_custom_rules
from ._rule_loader_domain import _find_active_domains as _find_active_domains
from ._rule_loader_domain import _load_domain_rule_file as _load_domain_rule_file
from ._rule_loader_domain import load_domain_rules as load_domain_rules
from ._rule_loader_entry import get_language_rules as get_language_rules
from ._rule_loader_entry import load_rules as load_rules
from ._rule_loader_entry import load_rules_for_language as load_rules_for_language
from ._rule_loader_guard import _CUSTOM_RULE_ID_RECOMMENDED_RE as _CUSTOM_RULE_ID_RECOMMENDED_RE
from ._rule_loader_guard import _DANGEROUS_PATTERN_LOGGED as _DANGEROUS_PATTERN_LOGGED
from ._rule_loader_guard import _drop_dangerous_patterns as _drop_dangerous_patterns
from ._rule_loader_guard import _has_invalid_rule_id as _has_invalid_rule_id
from ._rule_loader_guard import _pattern_is_dangerous as _pattern_is_dangerous
from ._rule_loader_guard import _pattern_is_invalid as _pattern_is_invalid
from ._rule_loader_guard import _strict_custom_rule_ids_enabled as _strict_custom_rule_ids_enabled
from ._rule_loader_loading import _GENERATED_RULES_CACHE as _GENERATED_RULES_CACHE
from ._rule_loader_loading import _get_embedded_rules as _get_embedded_rules
from ._rule_loader_loading import _load_common_rules as _load_common_rules
from ._rule_loader_loading import _load_common_rules_cached as _load_common_rules_cached
from ._rule_loader_loading import _load_generated_rules as _load_generated_rules
from ._rule_loader_loading import _load_language_rules_with_fallback as _load_language_rules_with_fallback
from ._rule_loader_loading import _load_universal_rules as _load_universal_rules
from ._rule_loader_loading import _load_universal_rules_cached as _load_universal_rules_cached
from ._rule_loader_loading import _merge_common_rules as _merge_common_rules
from ._rule_loader_loading import _rules_hash as _rules_hash
from ._rule_loader_loading import _rules_hash_cached as _rules_hash_cached
from ._rule_loader_loading import _try_load_yaml as _try_load_yaml

__all__ = [
    "_CACHE_DIR_ENV",
    "_CUSTOM_RULE_ID_RECOMMENDED_RE",
    "_DANGEROUS_PATTERN_LOGGED",
    "_DEFAULT_DISK_CACHE_DIR",
    "_DISK_CACHE_DIR",
    "_DISK_CACHE_FILE",
    "_FILE_HASH_CACHE",
    "_GENERATED_RULES_CACHE",
    "_find_active_domains",
    "_HAS_FCNTL",
    "_RULE_CACHE",
    "_RULE_SNAPSHOT_CACHE",
    "_snapshot_key",
    "_snapshot_lookup",
    "_snapshot_store",
    "_disk_cache_lock",
    "_drop_dangerous_patterns",
    "_file_hash",
    "_get_embedded_rules",
    "_has_invalid_rule_id",
    "_load_cache",
    "_load_common_rules",
    "_load_common_rules_cached",
    "_load_disk_cache",
    "_load_disk_cache_locked",
    "_load_domain_rule_file",
    "_load_generated_rules",
    "_load_language_rules_with_fallback",
    "_load_single_custom_file",
    "_load_universal_rules",
    "_load_universal_rules_cached",
    "_merge_anti_patterns",
    "_merge_common_rules",
    "_merge_dict_or_list_section",
    "_merge_rules",
    "_pattern_is_dangerous",
    "_pattern_is_invalid",
    "_rule_id_prefix",
    "_rules_hash",
    "_rules_hash_cached",
    "_save_cache",
    "_save_disk_cache",
    "_save_disk_cache_locked",
    "_strict_custom_rule_ids_enabled",
    "_superseded_rule_ids",
    "_try_load_yaml",
    "fcntl",
    "get_language_rules",
    "guard_pattern",
    "load_custom_rules",
    "load_domain_rules",
    "load_rules",
    "load_rules_for_language",
    "logger",
    "rules_dir",
]
