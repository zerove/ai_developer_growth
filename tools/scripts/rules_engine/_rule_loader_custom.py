"""rule_loader 自定义规则合并（拆分自 rule_loader，见 ADR-099~105 波次）。

方法/函数体由 AST 段落逐字搬移；跨域调用（危险模式过滤、按 ID 合并、
单文件加载）经门面解析，保住对门面属性的 patch 面。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


def _facade() -> Any:
    """解析当前导入别名下的门面模块（ADR-103 解析器模式）。

    经门面取属性可保住 monkeypatch 面：测试 patch 的是门面模块属性
    （``_DISK_CACHE_DIR``/``rules_dir`` 等），本子模块在调用时读到门面
    当前值。门面缺失时回退本模块（直接导入子模块的场景）。
    """
    return sys.modules.get(f"{__package__}.rule_loader") or sys.modules[__name__]


def load_custom_rules(project_dir: Path) -> dict[str, Any]:
    """委托 `_config_loader.load_project_config` 并适配引擎输出形状（ADR-095）。

    真源负责两层联合合并（`.adg/rules.yml` + 全局层）；本函数再叠加
    legacy `.ai-rules/*.yml` 目录层并做危险模式过滤，输出形状不变:
    `{"anti_patterns": [...], "naming": {...}, "thresholds": {...}}`。
    """
    from tools.scripts._config_loader import load_project_config

    merged = load_project_config(project_dir)
    custom: dict[str, Any] = {
        "anti_patterns": list(merged.get("custom_rules") or []),
        "naming": dict(merged.get("naming") or {}),
        "thresholds": dict(merged.get("thresholds") or {}),
    }

    # Source 3: Legacy .ai-rules/*.yml directory
    ai_rules_dir = project_dir / ".ai-rules"
    if ai_rules_dir.is_dir():
        for rule_file in sorted(ai_rules_dir.glob("*.yml")):
            _facade()._load_single_custom_file(rule_file, custom)

    # .adg/rules.yml 与 .ai-rules/*.yml 都**在仓库内**, 作者即 PR 贡献者,
    # 与 load_rules 同一信任边界
    return _facade()._drop_dangerous_patterns(custom)


def _load_single_custom_file(rule_file: Path, custom: dict[str, Any]) -> None:
    """Load a single custom rule file and merge into custom dict."""
    try:
        import yaml
    except ImportError:
        _facade().logger.info("Warning: PyYAML not installed. Custom rules skipped.", file=sys.stderr)
        return

    try:
        with open(rule_file) as f:
            data = yaml.safe_load(f)
        if not isinstance(data, dict):
            return

        # Merge rules (override by ID): custom_rules 为 canonical key,
        # anti_patterns 为 legacy 别名, 两者同时存在时按顺序合并
        legacy = list(data.get("anti_patterns") or [])
        canonical = list(data.get("custom_rules") or [])
        new_patterns = legacy + canonical
        custom["anti_patterns"].extend(new_patterns)

        # Merge naming rules
        if "naming" in data:
            custom["naming"].update(data["naming"])

        # Merge thresholds (override)
        if "thresholds" in data:
            custom["thresholds"].update(data["thresholds"])

    except Exception as e:  # noqa: BLE001 -- 加载自定义规则文件为旁路边界，失败打印警告继续
        print(f"Warning: Failed to load {rule_file}: {e}", file=sys.stderr)


def _merge_rules(base: dict[str, Any], custom: dict[str, Any]) -> dict[str, Any]:
    """Merge custom rules into base rules. Custom overrides by ID.

    ADR-092 合并语义单源（超集）：
    - anti_patterns / naming_conventions / complexity（list 类目）走统一的
      按 ID 合并：custom 同 ID 且仅含 severity_override 时仅改 severity，
      否则整条替换，新 ID 追加；
    - naming / thresholds 若 custom 为 dict 则 dict 更新（custom 覆盖）；
      naming 若为 list 则同样走 list 类目合并。
    原 legacy rules_loader 的 update() 原地合并语义已废弃（整条替换胜出），
    且本函数不修改入参（返回新 dict，条目引用语义同 _common.merge_anti_patterns）。
    """
    merged = dict(base)

    for category in ("anti_patterns", "naming_conventions", "complexity"):
        custom_items = custom.get(category)
        if isinstance(custom_items, list) and custom_items:
            merged[category] = _facade()._merge_anti_patterns(
                [item for item in (merged.get(category) or []) if isinstance(item, dict)],
                [item for item in custom_items if isinstance(item, dict)],
            )
        elif custom_items and category not in merged:
            # custom 为 dict 型同名段（如历史 naming_conventions dict 形状）:
            # 保留 custom 原样, 不做 list 合并
            merged[category] = custom_items

    _facade()._merge_dict_or_list_section(merged, custom, "naming")

    if custom.get("thresholds"):
        thresholds = custom["thresholds"]
        if isinstance(thresholds, dict):
            merged.setdefault("thresholds", {}).update(thresholds)

    return merged


def _merge_dict_or_list_section(merged: dict[str, Any], custom: dict[str, Any], key: str) -> None:
    """合并 naming 段：custom 为 list 走按 ID 合并，dict 走 dict 更新。"""
    custom_value = custom.get(key)
    if not custom_value:
        return
    if isinstance(custom_value, list):
        merged[key] = _facade()._merge_anti_patterns(list(merged.get(key) or []), list(custom_value))
    elif isinstance(custom_value, dict):
        merged.setdefault(key, {}).update(custom_value)
