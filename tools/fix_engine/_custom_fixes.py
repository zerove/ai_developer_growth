"""自定义 Fix 规则加载与注册。"""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import Any

import yaml


def load_custom_fixes(project_dir: str | Path) -> dict[str, dict[str, Any]]:
    """Load custom fixes from .adg/fixes.yml."""
    config_file = Path(project_dir) / ".adg" / "fixes.yml"
    if not config_file.exists():
        return {}

    try:
        data = yaml.safe_load(config_file.read_text()) or {}
        fixes = data.get("fixes", {})
        return {k: v for k, v in fixes.items()} if isinstance(fixes, dict) else {}
    except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError, TypeError, AttributeError):  # noqa: BLE001 -- 读取 .adg/fixes.yml 的 yaml 解析边界，失败返空 dict（含 yaml.YAMLError：PyYAML 解析错误非 ValueError 子类）
        return {}


def save_custom_fix(
    project_dir: str | Path,
    language: str,
    rule_id: str,
    pattern: str,
    replacement: str,
    description: str = "",
) -> bool:
    """Save a custom fix rule to .adg/fixes.yml."""
    config_dir = Path(project_dir) / ".adg"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / "fixes.yml"

    existing: dict[str, Any] = {}
    if config_file.exists():
        with suppress(OSError, UnicodeDecodeError, ValueError, TypeError, AttributeError):  # noqa: BLE001 -- 读取既有 fixes.yml 的 yaml 解析边界，损坏时从空字典重建
            existing = yaml.safe_load(config_file.read_text()) or {}

    if "fixes" not in existing:
        existing["fixes"] = {}
    if language not in existing["fixes"]:
        existing["fixes"][language] = {}

    existing["fixes"][language][rule_id] = {
        "pattern": pattern,
        "replacement": replacement,
        "description": description,
    }

    config_file.write_text(yaml.dump(existing, default_flow_style=False))
    return True
