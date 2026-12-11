"""项目配置（`.adg/rules.yml`）加载的唯一真源（ADR-095）。

全局层 `~/.config/adg/rules.yml` 先读、项目层 `.adg/rules.yml` 后读，
合并采用联合语义：列表键拼接、字典键增量更新、未知键后段覆盖。

`adg_cli/core.load_project_config` 与 `rules_engine/rule_loader.load_custom_rules`
均委托至此；解析仍走 `adg_cli.detect._load_yaml` 一条链
（PyYAML 优先、手写回退）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

# 列表拼接键 / 字典更新键（其余键后段覆盖）
_LIST_MERGE_KEYS = ("custom_rules", "skip_patterns")
_DICT_MERGE_KEYS = ("severity_overrides", "framework_hints")


def find_project_config_path(dirpath: Path | None) -> Path | None:
    """从 dirpath 向上查找最近的 `.adg/rules.yml`。"""
    if not dirpath:
        return None
    search_path = dirpath.resolve() if isinstance(dirpath, Path) else Path(dirpath).resolve()
    visited: set[Path] = set()
    while search_path and search_path not in visited:
        visited.add(search_path)
        candidate = search_path / ".adg" / "rules.yml"
        if candidate.exists():
            return candidate
        search_path = search_path.parent
    return None


def normalize_custom_rules_keys(parsed: dict[str, Any]) -> dict[str, Any]:
    """把 legacy `anti_patterns` key 归一化并入 canonical `custom_rules`。

    不得整体覆盖——文件若同时含两个 key，须拼接而非替换。
    """
    result = dict(parsed)
    legacy = result.pop("anti_patterns", None)
    if legacy:
        result["custom_rules"] = list(result.get("custom_rules") or []) + list(legacy)
    return result


def merge_project_configs(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """联合合并两份项目配置：列表拼接、字典更新、未知键后段覆盖。

    字典更新递归一层：嵌套字典（如 `check.severity`）保留 base 键、
    override 同键覆盖（ADR-095 锁定 `core._merge_config` 原语义，
    `test_merge` 依赖此行为）。
    """
    result = dict(base)
    for key, value in override.items():
        existing = result.get(key)
        if isinstance(existing, list) and isinstance(value, list):
            result[key] = list(existing) + list(value)
        elif isinstance(existing, dict) and isinstance(value, dict):
            merged = dict(existing)
            merged.update(value)
            result[key] = merged
        else:
            result[key] = value
    return result


def load_project_config(dirpath: Path | None = None) -> dict[str, Any]:
    """加载全局 + 项目两层配置并联合合并。

    查找顺序：`~/.config/adg/rules.yml`（全局）→ 向上最近的
    `.adg/rules.yml`（项目，覆盖全局）。任一层解析失败均跳过该层。
    无 PyYAML 时 `_load_yaml` 内建手写回退，此处仅捕获解析期错误，
    不预先 `import yaml`（否则无 PyYAML 环境会先在此处崩）。
    """
    from tools.scripts.adg_cli.detect import _load_yaml

    try:
        import yaml

        yaml_error: type[Exception] = yaml.YAMLError  # type: ignore[attr-defined]
    except ImportError:
        yaml_error = ValueError

    config: dict[str, Any] = {
        "custom_rules": [],
        "skip_patterns": [],
        "severity_overrides": {},
        "framework_hints": {},
    }

    global_config_path = Path.home() / ".config" / "adg" / "rules.yml"
    if global_config_path.exists():
        try:
            global_config = normalize_custom_rules_keys(_load_yaml(global_config_path))
            config = merge_project_configs(config, global_config)
        except (OSError, yaml_error):
            pass  # global config optional

    project_config_path = find_project_config_path(dirpath)
    if project_config_path:
        try:
            project_config = normalize_custom_rules_keys(_load_yaml(project_config_path))
            config = merge_project_configs(config, project_config)
        except (OSError, yaml_error):
            pass  # project config optional

    return config
