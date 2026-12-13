"""
配置加载器

负责:
- 发现配置文件
- 合并继承链
- 环境变量覆盖
- Schema 验证
- 热重载监听

门面说明: 本模块为门面（拆分自原 loader.py，逐字搬移至域子模块），
仅绑定全局配置状态真源与原全部顶层符号再导出，不定义业务逻辑。
- ``_loader_env``: 环境变量路径解析与覆盖应用
- ``_loader_convert``: 字典转 GovernanceConfig 嵌套转换
- ``_loader_files``: YAML/TOML/CFG 文件加载与 extends 继承链
- ``_loader_entry``: 加载入口、单例、热重载监听与默认模板
- ``_loader_resolver``: 子模块到门面的属性解析器（ADR-103 模式）
- ``_loader_merge``: 既有纯合并/转换辅助（拆分前已存在，零触碰）

全局配置状态（``_config_instance``/``_config_lock``/``_config_mtime``/
``_config_path``）单真源在本门面：子模块读写一律经解析器读取门面当前
属性，故测试对门面属性的直接赋值/patch/monkeypatch 在真实路径生效。
"""

from __future__ import annotations

import threading
from pathlib import Path

from ._loader_convert import (
    _convert_exception_rule as _convert_exception_rule,
)
from ._loader_convert import (
    _convert_language_config as _convert_language_config,
)
from ._loader_convert import (
    _convert_parallel_config as _convert_parallel_config,
)
from ._loader_convert import (
    _convert_tool_config as _convert_tool_config,
)
from ._loader_convert import _dict_to_config as _dict_to_config
from ._loader_entry import _build_config_instance as _build_config_instance
from ._loader_entry import _load_config_dict as _load_config_dict
from ._loader_entry import _resolve_config_path as _resolve_config_path
from ._loader_entry import create_default_config as create_default_config
from ._loader_entry import get_config as get_config
from ._loader_entry import load_config as load_config
from ._loader_entry import reload_config as reload_config
from ._loader_entry import watch_config as watch_config
from ._loader_env import _KNOWN_COMPOUND_KEYS as _KNOWN_COMPOUND_KEYS
from ._loader_env import _apply_env_overrides as _apply_env_overrides
from ._loader_env import _known_sections as _known_sections
from ._loader_env import _parse_env_path as _parse_env_path
from ._loader_env import _set_nested_value as _set_nested_value
from ._loader_files import _load_cfg_config as _load_cfg_config
from ._loader_files import _load_toml_config as _load_toml_config
from ._loader_files import _load_yaml_file as _load_yaml_file
from ._loader_files import _resolve_extends as _resolve_extends
from ._loader_merge import _dataclass_to_dict as _dataclass_to_dict
from ._loader_merge import _deep_merge as _deep_merge
from ._loader_merge import _merge_lists as _merge_lists
from .models import GovernanceConfig as GovernanceConfig

# 全局配置实例与锁（单真源在本门面，子模块经解析器读写门面当前属性）
_config_instance: GovernanceConfig | None = None
_config_lock = threading.RLock()
_config_mtime: float = 0.0
_config_path: Path | None = None

__all__ = [
    "_KNOWN_COMPOUND_KEYS",
    "_apply_env_overrides",
    "_build_config_instance",
    "_convert_exception_rule",
    "_convert_language_config",
    "_convert_parallel_config",
    "_convert_tool_config",
    "_dataclass_to_dict",
    "_deep_merge",
    "_dict_to_config",
    "_known_sections",
    "_load_cfg_config",
    "_load_config_dict",
    "_load_toml_config",
    "_load_yaml_file",
    "_merge_lists",
    "_parse_env_path",
    "_resolve_config_path",
    "_resolve_extends",
    "_set_nested_value",
    "create_default_config",
    "get_config",
    "load_config",
    "reload_config",
    "watch_config",
]
