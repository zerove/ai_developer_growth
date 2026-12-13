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

# 顶层节别名 -> 规范名。与 _loader_env._known_sections 中的别名保持一致:
# 环境变量 (JCODE_GOVERNANCE_QUALITYGATES_*) 与 YAML 手写都可能用连写别名,
# 转换层必须归一, 否则别名节会被静默丢弃。规范名与别名同时出现时
# 规范名优先 (dict 节按层合并、别名打底)。
_SECTION_ALIASES: dict[str, str] = {
    "qualitygates": "quality_gates",
    "supplychain": "supply_chain",
    "githooks": "git_hooks",
}


def _known_kwargs(cls: type, d: dict[str, Any]) -> dict[str, Any]:
    """只保留 dataclass 真正声明的字段, 未知键忽略 (YAML 向前兼容)。"""
    known = {f.name for f in fields(cls)}
    return {k: v for k, v in d.items() if k in known}


def _section(data: dict[str, Any], canonical: str) -> dict[str, Any]:
    """取顶层节: 规范名优先, 缺失时回退别名; 两者同为 dict 时别名打底合并。"""
    alias = next((a for a, c in _SECTION_ALIASES.items() if c == canonical), None)
    primary = data.get(canonical)
    if alias is None or alias not in data:
        return primary if isinstance(primary, dict) else {}
    fallback = data.get(alias)
    if isinstance(primary, dict) and isinstance(fallback, dict):
        return {**fallback, **primary}
    chosen = primary if primary is not None else fallback
    return chosen if isinstance(chosen, dict) else {}


def _as_dict(value: object) -> dict[str, Any]:
    """非 dict 节值归一为空 dict, 单个坏节不拖垮整份配置。"""
    return value if isinstance(value, dict) else {}


def _convert_tool_config(d: dict[str, Any]) -> ToolConfig:
    """处理 severity_threshold 枚举转换; 未知键忽略, 缺 command 由构造器抛 TypeError 由调用方跳过该条目。"""
    if not isinstance(d, dict):
        raise TypeError(f"ToolConfig 条目须为 dict, 实际为 {type(d).__name__}")
    d = _known_kwargs(ToolConfig, dict(d))
    if "severity_threshold" in d and isinstance(d["severity_threshold"], str):
        d["severity_threshold"] = SeverityLevel(d["severity_threshold"])
    return ToolConfig(**d)


def _convert_language_config(d: dict[str, Any]) -> LanguageConfig:
    if not isinstance(d, dict):
        raise TypeError(f"LanguageConfig 条目须为 dict, 实际为 {type(d).__name__}")
    tools = {}
    for k, v in _as_dict(d.get("tools")).items():
        if isinstance(k, str):
            try:
                cat = ToolCategory(k)
            except ValueError:
                continue
        else:
            cat = k
        try:
            tools[cat] = _resolve_attr("_convert_tool_config")(v)
        except (TypeError, ValueError):
            continue  # 缺必填字段/枚举非法: 跳过该工具, 不拖垮整份配置
    return LanguageConfig(**_known_kwargs(LanguageConfig, {**d, "tools": tools}))


def _convert_exception_rule(d: dict[str, Any]) -> ExceptionRule:
    if not isinstance(d, dict):
        raise TypeError(f"ExceptionRule 条目须为 dict, 实际为 {type(d).__name__}")
    d = dict(d)
    # 兼容手写 YAML 的 rule_id 别名: 模型字段名是 rule, 直接过滤会丢规则
    # 并因缺必填字段抛 TypeError; 别名值在过滤前规范化为 rule。
    if "rule" not in d and "rule_id" in d:
        d["rule"] = d["rule_id"]
    if "severity" in d and isinstance(d["severity"], str):
        d["severity"] = SeverityLevel(d["severity"])
    # 只传 ExceptionRule 真正声明的字段: .jcode/governance.yaml 与
    # exceptions.yaml 的条目里带有 metadata 键, 直接 **d 展开会让整个配置
    # 加载抛 TypeError —— 一个多余字段就能让配置整体不可用。忽略未知键同时
    # 让 YAML 向前兼容。
    known = {f.name for f in fields(ExceptionRule)}
    return ExceptionRule(**{k: v for k, v in d.items() if k in known})


def _convert_parallel_config(d: dict[str, Any]) -> ParallelConfig:
    if not isinstance(d, dict):
        raise TypeError(f"ParallelConfig 条目须为 dict, 实际为 {type(d).__name__}")
    per_cat = {}
    for k, v in _as_dict(d.get("per_category")).items():
        if isinstance(k, str):
            try:
                cat = ToolCategory(k)
            except ValueError:
                continue
        else:
            cat = k
        per_cat[cat] = v
    return ParallelConfig(**_known_kwargs(ParallelConfig, {**d, "per_category": per_cat}))


def _dict_to_config(data: dict[str, Any]) -> GovernanceConfig:
    """将字典转换为 GovernanceConfig (处理嵌套 dataclass)

    别名节 (qualitygates/supplychain/githooks) 经 _section 归一为规范名;
    单个条目缺必填字段或枚举非法时跳过该条目, 不拖垮整份配置;
    各节与嵌套 dataclass 只传真正声明的字段, 未知键忽略。
    """
    from .models import GovernanceConfig

    data = _as_dict(data)

    def _safe(cls: type, raw: object) -> object:
        """单节构造容错: 非 dict/缺字段/未知值错误 -> 该节默认实例。"""
        try:
            return cls(**_known_kwargs(cls, _as_dict(raw)))
        except (TypeError, ValueError):
            return cls()

    def _tool_map(raw: object) -> dict[ToolCategory, ToolConfig]:
        out: dict[ToolCategory, ToolConfig] = {}
        for k, v in _as_dict(raw).items():
            if isinstance(k, str):
                try:
                    cat = ToolCategory(k)
                except ValueError:
                    continue
            else:
                cat = k
            try:
                out[cat] = _resolve_attr("_convert_tool_config")(v)
            except (TypeError, ValueError):
                continue  # 缺 command 等必填字段: 跳过该工具条目
        return out

    def _language_map(raw: object) -> dict[str, LanguageConfig]:
        out: dict[str, LanguageConfig] = {}
        for k, v in _as_dict(raw).items():
            try:
                out[str(k)] = _resolve_attr("_convert_language_config")(v)
            except (TypeError, ValueError):
                continue  # 非 dict 条目跳过
        return out

    def _exception_list(raw: object) -> list[ExceptionRule]:
        out: list[ExceptionRule] = []
        for e in raw if isinstance(raw, list) else []:
            try:
                out.append(_resolve_attr("_convert_exception_rule")(e))
            except (TypeError, ValueError):
                continue  # 缺 id/rule 等必填字段: 跳过该例外条目
        return out

    def _gate_map(raw: object) -> dict[str, QualityGateConfig]:
        out: dict[str, QualityGateConfig] = {}
        for k, v in _as_dict(raw).items():
            gate = _safe(QualityGateConfig, v)
            out[str(k)] = gate if isinstance(gate, QualityGateConfig) else QualityGateConfig()
        return out

    def _parallel(raw: object) -> ParallelConfig:
        try:
            return _resolve_attr("_convert_parallel_config")(_as_dict(raw))
        except (TypeError, ValueError):
            return ParallelConfig()

    # 转换嵌套结构
    converted = {
        "version": data.get("version", 1),
        "extends": data.get("extends", []),
        "languages": _language_map(data.get("languages")),
        "default_tools": _tool_map(data.get("default_tools")),
        "exceptions": _exception_list(data.get("exceptions")),
        "quality_gates": _gate_map(_section(data, "quality_gates")),
        "baseline": _safe(BaselineConfig, data.get("baseline")),
        "secrets": _safe(SecretScanConfig, data.get("secrets")),
        "supply_chain": _safe(SupplyChainConfig, _section(data, "supply_chain")),
        "cache": _safe(CacheConfig, data.get("cache")),
        "parallel": _parallel(data.get("parallel")),
        "output": _safe(OutputConfig, data.get("output")),
        "git_hooks": _safe(GitHooksConfig, _section(data, "git_hooks")),
        "metrics": _safe(MetricsConfig, data.get("metrics")),
        "custom": _as_dict(data.get("custom")),
    }

    return GovernanceConfig(**converted)


__all__ = [
    "_convert_exception_rule",
    "_convert_language_config",
    "_convert_parallel_config",
    "_convert_tool_config",
    "_dict_to_config",
]
