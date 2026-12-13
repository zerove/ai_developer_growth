"""config.loader 文件加载域真源（拆分自 loader.py）：三格式加载与 extends 继承链。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts._common import load_yaml

from ._loader_merge import _deep_merge
from ._loader_resolver import _resolve_attr


def _load_yaml_file(path: Path) -> dict[str, Any] | None:
    """加载单个 YAML 文件"""
    if not path.exists():
        return None
    data = load_yaml(path)
    if data is None:
        print(f"⚠️  无法加载配置 {path}")
        return None
    return data or {}


def _load_toml_config(path: Path) -> dict[str, Any] | None:
    """从 pyproject.toml 读取 [tool.jcode.governance]"""
    if not path.exists():
        return None
    try:
        import tomllib

        with open(path, "rb") as f:
            data: dict[str, Any] = tomllib.load(f)
        governance = data.get("tool", {}).get("jcode", {}).get("governance", {})
        if not isinstance(governance, dict):
            return None
        return governance
    except (OSError, ValueError, TypeError, AttributeError):  # noqa: BLE001 -- 解析 pyproject.toml 的 tomllib 边界，失败返 None 回退其他配置源
        return None


def _load_cfg_config(path: Path) -> dict[str, Any] | None:
    """从 setup.cfg 读取 [jcode:governance]"""
    if not path.exists():
        return None
    try:
        import configparser

        parser = configparser.ConfigParser()
        parser.read(path)
        if parser.has_section("jcode:governance"):
            return dict(parser["jcode:governance"])
        return None
    except (OSError, ValueError, configparser.Error):  # noqa: BLE001 -- 解析 setup.cfg 的 configparser 边界，失败返 None 回退其他配置源
        return None


def _resolve_extends(config_dict: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    """解析继承链 extends: [base, team, org]"""
    extends = config_dict.get("extends", [])
    if not extends:
        return config_dict

    # 移除 extends 避免递归
    local_config = {k: v for k, v in config_dict.items() if k != "extends"}

    # 从第一个开始合并 (最后一个优先级最高)
    merged: dict[str, Any] = {}
    for ext in extends:
        ext_path = base_dir / ext
        if not ext_path.is_absolute():
            ext_path = base_dir / ext
        if ext_path.suffix not in (".yaml", ".yml"):
            ext_path = ext_path.with_suffix(".yaml")

        ext_config = _resolve_attr("_load_yaml_file")(ext_path)
        if ext_config:
            merged = _deep_merge(merged, ext_config)

    # 最后合并本地配置 (最高优先级)
    merged = _deep_merge(merged, local_config)
    return merged


__all__ = ["_load_cfg_config", "_load_toml_config", "_load_yaml_file", "_resolve_extends"]
