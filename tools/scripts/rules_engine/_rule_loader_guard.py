"""rule_loader 危险模式与规则 ID 校验（拆分自 rule_loader，见 ADR-099~105 波次）。

载入点 ReDoS 闸门真源：``guard_pattern`` 标准形态调用点在本文件（1 处），
门面 rule_loader.py 不再直接调用。结构守卫清单迁移由主会话裁决（报告列明）。
方法/函数体由 AST 段落逐字搬移，仅调用点改为经门面解析（保 patch 面）。
"""

from __future__ import annotations

import os
import re
import sys
from typing import Any


def _facade() -> Any:
    """解析当前导入别名下的门面模块（ADR-103 解析器模式）。

    经门面取属性可保住 monkeypatch 面：测试 patch 的是门面模块属性
    （``_DISK_CACHE_DIR``/``rules_dir`` 等），本子模块在调用时读到门面
    当前值。门面缺失时回退本模块（直接导入子模块的场景）。
    """
    return sys.modules.get(f"{__package__}.rule_loader") or sys.modules[__name__]


# ── 规则 pattern 的 ReDoS 闸门 ─────────────────────────────
#
# 为什么在**载入点**而不是每个调用点各守一次:
# 全仓有 60+ 处 ``re.search/finditer/sub`` 的 pattern 来自规则配置, 而规则配置的
# 作者是**规则文件的提交者** —— 在本项目即外部 PR 贡献者。逐点接线必然漏, 且漏点
# 不可见(审计报告曾因两个同名文件混淆而漏掉 tools/scripts/auto_fix.py, 连续两轮
# 未被发现)。在载入点拦一次, 下游全部调用点自动免疫。
#
# 为什么可安全地默认关闭: 已发行的 924 条规则 pattern 逐条静态分析, 命中 0 条 ——
# 即本闸门对现有行为是**可证明的 no-op**, 只对未来提交进来的规则生效。
# 失败策略是"丢弃该规则并告警", 绝不抛异常: 配置问题不应让检查器整体挂掉
# (这正是 ADR-078 那类 fail-open 的反面 —— 此处是 fail-closed 于单条规则)。

_DANGEROUS_PATTERN_LOGGED: set[str] = set()


def _pattern_is_dangerous(pattern: object, origin: str) -> bool:
    """pattern 呈疑似回溯结构时返回 True; origin 仅用于去重告警。"""
    if not isinstance(pattern, str) or not pattern:
        return False
    if not _facade().guard_pattern(pattern, origin):
        return False
    if origin not in _facade()._DANGEROUS_PATTERN_LOGGED:
        _facade()._DANGEROUS_PATTERN_LOGGED.add(origin)
        _facade().logger.warning(f"丢弃疑似灾难性回溯的规则 pattern: {origin}")
    return True


def _pattern_is_invalid(pattern: object, origin: str) -> bool:
    """pattern 为字符串但无法编译时返回 True。"""
    if not isinstance(pattern, str):
        return False
    try:
        import re

        re.compile(pattern)
    except re.error:
        _facade().logger.warning(f"丢弃无效正则的规则 pattern: {origin}")
        return True
    return False


_CUSTOM_RULE_ID_RECOMMENDED_RE = re.compile(r"[a-z0-9]+(?:[-_:.][a-z0-9]+)*")


def _strict_custom_rule_ids_enabled() -> bool:
    value = os.getenv("ADG_STRICT_CUSTOM_RULE_IDS", "").strip().lower()
    return value in {"1", "true", "yes", "on", "strict"}


def _has_invalid_rule_id(item: dict[str, Any]) -> bool:
    """规则 ID 缺失/为空/含空白时视为无效；严格模式下不符合推荐格式也视为无效。"""
    raw_id = item.get("id")
    if not isinstance(raw_id, str):
        rule_id = str(raw_id) if raw_id is not None else ""
        valid = bool(rule_id.strip()) and not any(ch.isspace() for ch in rule_id)
        normalized_id = rule_id.strip()
    else:
        normalized_id = raw_id.strip()
        valid = bool(normalized_id) and not any(ch.isspace() for ch in raw_id)
    if not valid:
        _facade().logger.warning(f"丢弃无效规则 ID 的 custom rule: id={raw_id!r}")
        return True
    if _facade()._strict_custom_rule_ids_enabled() and not _facade()._CUSTOM_RULE_ID_RECOMMENDED_RE.fullmatch(
        normalized_id
    ):
        _facade().logger.warning(f"丢弃不符合严格命名约定的 custom rule: id={raw_id!r}")
        return True
    return False


def _drop_dangerous_patterns(rules: dict[str, Any]) -> dict[str, Any]:
    """**就地删除**危险/无效规则并返回同一对象。

    必须真删而不是打标记: 下游是 `re.search(item["pattern"], ...)` 逐条执行,
    仅打标记的话危险 pattern 照常被执行, 闸门形同虚设。
    """
    anti_patterns = rules.get("anti_patterns")
    if isinstance(anti_patterns, list):
        kept: list[Any] = []
        for item in anti_patterns:
            if not isinstance(item, dict):
                kept.append(item)
                continue
            if _facade()._has_invalid_rule_id(item):
                continue
            rule_id = item.get("id", "?")
            pattern = item.get("pattern")
            if _facade()._pattern_is_dangerous(pattern, f"anti_patterns#{rule_id}") or _facade()._pattern_is_invalid(
                pattern, f"anti_patterns#{rule_id}"
            ):
                continue
            exclude_pattern = item.get("exclude_pattern")
            normalized_item = item
            if isinstance(exclude_pattern, str) and (
                _facade()._pattern_is_dangerous(exclude_pattern, f"anti_patterns#{rule_id}#exclude")
                or _facade()._pattern_is_invalid(exclude_pattern, f"anti_patterns#{rule_id}#exclude")
            ):
                normalized_item = {**item}
                normalized_item.pop("exclude_pattern", None)
            kept.append(normalized_item)
        rules["anti_patterns"] = kept

    naming = rules.get("naming")
    if isinstance(naming, dict):
        for lang, kinds in list(naming.items()):
            if not isinstance(kinds, dict):
                continue
            for kind, spec in list(kinds.items()):
                if not isinstance(spec, dict):
                    continue
                origin = f"naming#{lang}.{kind}"
                spec_pattern = spec.get("pattern")
                if _facade()._pattern_is_dangerous(spec_pattern, origin) or _facade()._pattern_is_invalid(
                    spec_pattern, origin
                ):
                    del kinds[kind]
    return rules
