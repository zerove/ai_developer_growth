"""config.loader 入口域真源（拆分自 loader.py）：加载入口、单例、热重载监听与默认模板。

全局配置状态（``_config_instance``/``_config_mtime``/``_config_path``/``_config_lock``）
单真源在门面 ``loader`` 模块：本子模块读写一律经 ``_loader_resolver``
解析门面当前属性，门面替换（测试直接赋值）即时生效。
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from ._loader_merge import _dataclass_to_dict
from ._loader_resolver import _resolve_attr, _set_attr
from .models import DEFAULT_CONFIG_PATHS, GovernanceConfig


def load_config(config_path: Path | str | None = None) -> GovernanceConfig:
    """加载配置 (V2.21 P5-33 拆分: 抽 _resolve_config_path + _load_config_dict).

    加载顺序 (后者覆盖前者):
    1. 默认值
    2. 继承链 (extends)
    3. 项目配置文件
    4. 环境变量
    """
    with _resolve_attr("_config_lock"):
        target_path = _resolve_attr("_resolve_config_path")(config_path)
        if target_path and target_path.exists():
            _set_attr("_config_path", target_path.resolve())
            mtime = _resolve_attr("_config_path").stat().st_mtime

            # 如果文件未变且已有缓存，直接返回
            if _resolve_attr("_config_instance") is not None and mtime == _resolve_attr("_config_mtime"):
                return _resolve_attr("_config_instance")

            _instance, _mtime = _resolve_attr("_build_config_instance")(target_path, mtime)
            _set_attr("_config_instance", _instance)
            _set_attr("_config_mtime", _mtime)
        else:
            # 无配置文件，使用默认值
            _set_attr("_config_instance", GovernanceConfig())
            _set_attr("_config_path", None)
            _set_attr("_config_mtime", 0.0)

        # 应用环境变量覆盖
        _set_attr("_config_instance", _resolve_attr("_apply_env_overrides")(_resolve_attr("_config_instance")))
        return _resolve_attr("_config_instance")


def _resolve_config_path(config_path: Path | str | None) -> Path | None:
    """解析配置文件路径 (config_path or DEFAULT_CONFIG_PATHS 第一个存在, 模块级 helper).

    Args:
        config_path: 显式指定路径 (None 时走默认)

    Returns:
        解析后 Path, 不存在返回 None
    """
    if config_path:
        return Path(config_path)
    for p in DEFAULT_CONFIG_PATHS:
        if p.exists():
            return p
    return None


def _build_config_instance(target_path: Path, mtime: float) -> tuple[GovernanceConfig, float]:
    """构造 GovernanceConfig + 更新 mtime (模块级 helper).

    处理 yaml/toml/cfg 三种格式 + 继承链 + dict → config 转换.

    Args:
        target_path: 配置文件路径
        mtime: 文件修改时间

    Returns:
        (config_instance, mtime) 元组
    """
    config_dict = _resolve_attr("_load_config_dict")(target_path)
    if config_dict:
        config_dict = _resolve_attr("_resolve_extends")(config_dict, target_path.parent)
        instance = _resolve_attr("_dict_to_config")(config_dict)
    else:
        instance = GovernanceConfig()
    return instance, mtime


def _load_config_dict(target_path: Path) -> dict[str, Any] | None:
    """按后缀加载配置字典 (模块级 helper).

    Args:
        target_path: 配置文件路径

    Returns:
        配置字典, 未知后缀返回 {}
    """
    if target_path.suffix in (".yaml", ".yml"):
        return _resolve_attr("_load_yaml_file")(target_path)
    if target_path.suffix == ".toml":
        return _resolve_attr("_load_toml_config")(target_path)
    if target_path.suffix == ".cfg":
        return _resolve_attr("_load_cfg_config")(target_path)
    return None


def get_config() -> GovernanceConfig:
    """获取当前配置 (懒加载)"""
    if _resolve_attr("_config_instance") is None:
        return _resolve_attr("load_config")()
    return _resolve_attr("_config_instance")


def reload_config() -> GovernanceConfig:
    """强制重新加载配置"""
    _set_attr("_config_mtime", 0.0)
    return _resolve_attr("load_config")()


def watch_config(callback: Callable[[], None], interval: float = 1.0) -> threading.Thread:
    """监听配置文件变化，变化时调用 callback

    返回监听线程，调用者需自行管理生命周期
    """

    def watcher() -> None:
        last_mtime = 0.0
        while True:
            if _resolve_attr("_config_path") and _resolve_attr("_config_path").exists():
                mtime = _resolve_attr("_config_path").stat().st_mtime
                if mtime != last_mtime:
                    last_mtime = mtime
                    _resolve_attr("reload_config")()
                    callback()
            threading.Event().wait(interval)

    thread = threading.Thread(target=watcher, daemon=True)
    thread.start()
    return thread


def create_default_config(output_path: Path) -> None:
    """生成默认配置文件模板"""
    default = GovernanceConfig()
    data = _dataclass_to_dict(default)
    data["version"] = 1
    data["extends"] = []

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    print(f"✅ 默认配置已生成: {output_path}")


__all__ = [
    "_build_config_instance",
    "_load_config_dict",
    "_resolve_config_path",
    "create_default_config",
    "get_config",
    "load_config",
    "reload_config",
    "watch_config",
]
