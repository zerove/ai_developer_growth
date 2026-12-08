"""rule_author 辅助函数。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def _build_rule(rule_details: dict[str, str]) -> dict[str, Any]:
    """Build rule dict from details."""
    new_rule: dict[str, Any] = {
        "id": rule_details["id"],
        "name": rule_details["name"],
        "severity": rule_details["severity"],
    }
    if rule_details["pattern"]:
        new_rule["pattern"] = rule_details["pattern"]
    if rule_details["message"]:
        new_rule["message"] = rule_details["message"]
    if rule_details["fix_hint"]:
        new_rule["fix_hint"] = rule_details["fix_hint"]
    return new_rule


def _summarize_validation(data: dict[str, Any], errors: int, warnings: int) -> None:
    """汇总校验结果并打印 (模块级 helper).

    Args:
        data: 规则字典
        errors: 错误计数
        warnings: 警告计数
    """
    if errors == 0 and warnings == 0:
        total_rules = sum(len(data.get(c, [])) for c in ["anti_patterns", "naming_conventions", "complexity"])
        print(f"  ✓ Valid ({total_rules} rules)")
    else:
        print(f"\n  {errors} errors, {warnings} warnings")


def _load_rule_file(filepath: Path) -> dict[str, Any] | None:
    """读取 + 校验 YAML 文件存在性 + 解析 (模块级 helper).

    Args:
        filepath: 规则 YAML 路径

    Returns:
        解析后的 data 字典, 文件不存在或 YAML 无效返回 None
    """
    if not filepath.exists():
        print(f"File not found: {filepath}")
        return None

    with open(filepath) as f:
        data = yaml.safe_load(f)

    if not data:
        print(f"Invalid YAML: {filepath}")
        return None
    return data


def _save_rule_file(rules_file: Path, data: dict[str, Any], rule_details: dict[str, Any], category: str) -> None:
    """保存规则到 YAML 文件 + 打印成功消息 (模块级 helper).

    Args:
        rules_file: 规则 YAML 路径
        data: 更新后 data 字典
        rule_details: 规则详情
        category: 规则类别
    """
    with open(rules_file, "w") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    print(f"Added rule '{rule_details['id']}' to {category}")
    print(f"  severity: {rule_details['severity']}")
    if rule_details["pattern"]:
        print(f"  pattern: {rule_details['pattern']}")
    print(f"  message: {rule_details['message']}")
