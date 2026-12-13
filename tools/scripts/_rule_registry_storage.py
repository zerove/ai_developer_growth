"""rule_registry 存储域真源（ADR-139）：路径、注册表与磁盘缓存读写。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.scripts._rule_registry_resolver import _resolve_attr


def _registry_dir() -> Path:
    """Get the registry directory path."""
    return Path.home() / ".jcode" / "registry"


def _packs_dir() -> Path:
    """Get the packs directory path."""
    return Path.home() / ".jcode" / "registry" / "packs"


def _registry_file() -> Path:
    """Get the registry file path."""
    return _resolve_attr("_registry_dir")() / "registry.json"


def _load_registry() -> dict[str, Any]:
    """Load registry from disk."""
    reg_file = _registry_file()
    if reg_file.exists():
        try:
            with open(reg_file) as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
                return {"packs": {}, "version": "1.0"}
        except json.JSONDecodeError:
            return {"packs": {}, "version": "1.0"}
    return {"packs": {}, "version": "1.0"}


def _save_registry(data: dict[str, Any]) -> None:
    """Save registry to disk."""
    _registry_file().parent.mkdir(parents=True, exist_ok=True)
    with open(_registry_file(), "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _load_disk_cache() -> dict[str, Any]:
    """Load rules from disk cache."""
    cache_file = _resolve_attr("_registry_file")().parent / "rules_cache.json"
    if cache_file.exists():
        try:
            import json

            with open(cache_file) as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
                return {}
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_disk_cache(data: dict[str, Any]) -> None:
    """Save rules to disk cache."""
    import json

    cache_file = _resolve_attr("_registry_file")().parent / "rules_cache.json"
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def init_registry() -> None:
    """Initialize the registry."""
    reg_dir = _resolve_attr("_registry_dir")()
    packs_dir = _resolve_attr("_packs_dir")()
    if reg_dir.exists() and packs_dir.exists():
        print("✅ Registry already exists")
        return
    reg_dir.mkdir(parents=True, exist_ok=True)
    packs_dir.mkdir(parents=True, exist_ok=True)
    _resolve_attr("_save_registry")({"packs": {}})
    print("✅ Registry initialized")
