"""配置加载器的纯合并/转换辅助函数。"""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any


def _merge_lists(base: list[Any], override: list[Any]) -> list[Any]:
    """列表合并: 去重保序。"""
    seen = set()
    merged = []
    for item in base + override:
        if item not in seen:
            seen.add(item)
            merged.append(item)
    return merged


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """深度合并字典，override 覆盖 base。"""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        elif key in result and isinstance(result[key], list) and isinstance(value, list):
            result[key] = _merge_lists(result[key], value)
        else:
            result[key] = value
    return result


def _dataclass_to_dict(obj: object) -> Any:
    """递归转换 dataclass 为字典。"""
    if is_dataclass(obj) and not isinstance(obj, type):
        return {k: _dataclass_to_dict(v) for k, v in asdict(obj).items()}
    elif isinstance(obj, list):
        return [_dataclass_to_dict(v) for v in obj]
    elif isinstance(obj, dict):
        return {k: _dataclass_to_dict(v) for k, v in obj.items()}
    else:
        return obj
