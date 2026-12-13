"""config.loader 字典转配置域真源（拆分自 loader.py）：嵌套 dataclass 转换。"""

from __future__ import annotations

from dataclasses import fields
from typing import Any

from ._loader_resolver import _resolve_attr
from .models import (
    BaselineConfig,
    CacheConfig,
    ExceptionRule,
    GitHooksConfig,
    GovernanceConfig,
    LanguageConfig,
    MetricsConfig,
    OutputConfig,
    ParallelConfig,
    QualityGateConfig,
    SecretScanConfig,
    SeverityLevel,
    SupplyChainConfig,
    ToolCategory,
    ToolConfig,
)


def _convert_tool_config(d: dict[str, Any]) -> ToolConfig:
    """处理 severity_threshold 枚举转换。"""
    if "severity_threshold" in d and isinstance(d["severity_threshold"], str):
        d["severity_threshold"] = SeverityLevel(d["severity_threshold"])
    return ToolConfig(**d)


def _convert_language_config(d: dict[str, Any]) -> LanguageConfig:
    tools = {}
    for k, v in d.get("tools", {}).items():
        if isinstance(k, str):
            try:
                cat = ToolCategory(k)
            except ValueError:
                continue
        else:
            cat = k
        tools[cat] = _resolve_attr("_convert_tool_config")(v)
    d = {**d, "tools": tools}
    return LanguageConfig(**d)


def _convert_exception_rule(d: dict[str, Any]) -> ExceptionRule:
    if "severity" in d and isinstance(d["severity"], str):
        d["severity"] = SeverityLevel(d["severity"])
    # 只传 ExceptionRule 真正声明的字段: .jcode/governance.yaml 与
    # exceptions.yaml 的条目里带有 metadata 键, 直接 **d 展开会让整个配置
    # 加载抛 TypeError —— 一个多余字段就能让配置整体不可用。忽略未知键同时
    # 让 YAML 向前兼容。
    known = {f.name for f in fields(ExceptionRule)}
    return ExceptionRule(**{k: v for k, v in d.items() if k in known})


def _convert_parallel_config(d: dict[str, Any]) -> ParallelConfig:
    per_cat = {}
    for k, v in d.get("per_category", {}).items():
        if isinstance(k, str):
            try:
                cat = ToolCategory(k)
            except ValueError:
                continue
        else:
            cat = k
        per_cat[cat] = v
    d = {**d, "per_category": per_cat}
    return ParallelConfig(**d)


def _dict_to_config(data: dict[str, Any]) -> GovernanceConfig:
    """将字典转换为 GovernanceConfig (处理嵌套 dataclass)"""
    from .models import GovernanceConfig

    # 转换嵌套结构
    converted = {
        "version": data.get("version", 1),
        "extends": data.get("extends", []),
        "languages": {k: _resolve_attr("_convert_language_config")(v) for k, v in data.get("languages", {}).items()},
        "default_tools": {
            ToolCategory(k): _resolve_attr("_convert_tool_config")(v) for k, v in data.get("default_tools", {}).items()
        },
        "exceptions": [_resolve_attr("_convert_exception_rule")(e) for e in data.get("exceptions", [])],
        "quality_gates": {k: QualityGateConfig(**v) for k, v in data.get("quality_gates", {}).items()},
        "baseline": BaselineConfig(**data.get("baseline", {})),
        "secrets": SecretScanConfig(**data.get("secrets", {})),
        "supply_chain": SupplyChainConfig(**data.get("supply_chain", {})),
        "cache": CacheConfig(**data.get("cache", {})),
        "parallel": _resolve_attr("_convert_parallel_config")(data.get("parallel", {})),
        "output": OutputConfig(**data.get("output", {})),
        "git_hooks": GitHooksConfig(**data.get("git_hooks", {})),
        "metrics": MetricsConfig(**data.get("metrics", {})),
        "custom": data.get("custom", {}),
    }

    return GovernanceConfig(**converted)


__all__ = [
    "_convert_exception_rule",
    "_convert_language_config",
    "_convert_parallel_config",
    "_convert_tool_config",
    "_dict_to_config",
]
