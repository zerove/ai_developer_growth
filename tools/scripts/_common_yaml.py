"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any


def load_yaml(filepath: Path) -> dict[str, Any] | None:
    """Load YAML file safely.

    返回 None 仅表示文件缺失或内容为空; 解析失败/权限错误时记录
    警告日志后仍返回 None 并保留返回值语义 (优化方案 P0: 此前
    任意异常都被静默折叠为 None, 调用方无法区分「无配置」与
    「配置坏了」)。
    """
    try:
        import yaml
    except ImportError:
        logging.getLogger(__name__).warning("PyYAML 未安装, load_yaml 返回 None: %s", filepath)
        return None
    try:
        with open(filepath) as f:
            result: dict[str, Any] | None = yaml.safe_load(f)
            return result
    except FileNotFoundError:
        return None
    except (OSError, yaml.YAMLError) as exc:
        logging.getLogger(__name__).warning("YAML 读取失败 %s: %s", filepath, exc)
        return None


def save_yaml(filepath: Path, data: dict[str, Any]) -> None:
    """Save data to YAML file."""
    import yaml

    with open(filepath, "w") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
