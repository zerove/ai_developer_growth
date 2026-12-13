"""YAML 规则解析域（detect.py 拆分）：``_load_yaml`` 与手写解析器。

由门面 detect.py 再导出全部符号；``_load_yaml`` 为同一性契约对象
（``tools.scripts._config_loader`` 与 ``adg_cli.rules`` 均 from-import），
仅经门面再导出，子模块本体即门面属性同一对象。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _load_yaml(path: Path) -> dict[str, Any]:
    """Load YAML file. Tries PyYAML first, falls back to simple parser."""
    try:
        import yaml

        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except ImportError:
        return _simple_yaml_parse(path)
    except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError, TypeError, AttributeError):  # noqa: BLE001 -- yaml 解析回退边界，失败返空 dict（ImportError 已单独处理）（含 yaml.YAMLError：PyYAML 解析错误非 ValueError 子类）
        return {}


# 规则型 section: 这两类 key 下的 `- key: value` 列表项是一条条规则
_RULE_SECTIONS = ("anti_patterns", "custom_rules")


def _simple_yaml_parse(path: Path) -> dict[str, Any]:
    """Minimal YAML parser for anti_patterns.yml and config files (no PyYAML needed).

    支持 `.adg/rules.yml` 的 canonical key `custom_rules` (legacy 别名
    `anti_patterns` 同样保留), 与 PyYAML 解析结果结构对齐。
    """
    content = path.read_text(encoding="utf-8")
    result: dict[str, Any] = {"anti_patterns": []}
    current_rule: dict[str, Any] | None = None
    current_section: str | None = None

    for line in content.splitlines():
        current_rule, current_section = _process_line(line, result, current_rule, current_section)

    # Append last rule if any (按所属 section 收尾, 防止串到 anti_patterns)
    if current_rule is not None:
        if current_section in _RULE_SECTIONS:
            result[current_section].append(current_rule)
        current_rule = None

    return result


def _finalize_rule(
    result: dict[str, Any],
    current_rule: dict[str, Any] | None,
    current_section: str | None,
) -> None:
    """把待收尾的规则落盘到所属 section (中文: 跨 section 前必须调用)."""
    if current_rule is None:
        return
    if current_section in _RULE_SECTIONS:
        result[current_section].append(current_rule)


def _process_line(
    line: str,
    result: dict[str, Any],
    current_rule: dict[str, Any] | None,
    current_section: str | None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Process a single line in YAML content."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return current_rule, current_section

    # 列表项 (check BEFORE top-level keys): "- key: value" 在规则 section 内
    # 开启一条新规则 —— 首字段不限于 id (`.adg/rules.yml` 以 `- category:` 开头)
    if stripped.startswith("- "):
        item_body = stripped[2:].strip()
        if current_section in _RULE_SECTIONS:
            if ":" in item_body:
                if current_rule is not None:
                    result[current_section].append(current_rule)
                current_rule = {}
                _apply_rule_field(current_rule, item_body)
            # 裸标量列表项 (无 key: value) 无法构成规则, 忽略
            return current_rule, current_section
        if current_section == "installed_packs":
            # installed_packs 是标量列表 (如 `- security-essentials`),
            # 必须在规则 section 之外, 否则会被误捕获为规则字段
            if item_body:
                result.setdefault("installed_packs", []).append(item_body.strip("'\""))
            return current_rule, current_section
        if current_section == "skip_patterns":
            _handle_skip_patterns_line(result, stripped)
        # 其他/未知 section 下的列表项: 不跨 section 捕获, 直接忽略
        return current_rule, current_section

    # Top-level keys (only lines NOT starting with space and NOT starting with -)
    if not line.startswith(" ") and not line.startswith("-") and ":" in stripped:
        # 任何顶层 key (含未知 key, 例如 installed_packs:) 都先收尾当前规则并
        # 重置 section, 防止后续列表项被误并入上一个 section
        if current_rule is not None:
            _finalize_rule(result, current_rule, current_section)
            current_rule = None
        current_rule, current_section = _process_top_level_key(line, stripped, result, current_rule, current_section)
        return current_rule, current_section

    # Handle section-specific content
    current_rule = _process_section_content(line, stripped, result, current_rule, current_section)
    return current_rule, current_section


def _process_top_level_key(
    line: str,
    stripped: str,
    result: dict[str, Any],
    current_rule: dict[str, Any] | None,
    current_section: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Process top-level key:value pairs."""
    key, _, val = stripped.partition(":")
    key = key.strip()
    val = val.strip().strip("'\"")

    # 默认重置 section: 未知顶层 key 之后的 `- item` 行不属于上一个 section
    current_section = None

    if key == "language":
        result["language"] = val
    elif key == "version":
        result["version"] = val
    elif key == "skip_patterns":
        current_section = "skip_patterns"
        result["skip_patterns"] = []
    elif key == "severity_overrides":
        current_section = "severity_overrides"
        result["severity_overrides"] = {}
    elif key == "framework_hints":
        current_section = "framework_hints"
        result["framework_hints"] = {}
    elif key in _RULE_SECTIONS:
        # custom_rules 为 canonical key, anti_patterns 为 legacy 别名
        current_section = key
        result.setdefault(key, [])
    elif key == "installed_packs":
        current_section = "installed_packs"
        result.setdefault(key, [])
    return current_rule, current_section


def _handle_skip_patterns_line(
    result: dict[str, Any],
    stripped: str,
) -> None:
    """处理 skip_patterns section 的列表项.

    V2.17 P2-4 拆分: 从 _process_section_content (D=21) 抽出.
    """
    if not stripped.startswith("- "):
        return
    pattern = stripped[2:].strip().strip("'\"")
    if pattern:
        result["skip_patterns"].append(pattern)


def _handle_kv_section_line(
    section_data: dict[str, str],
    stripped: str,
) -> None:
    """处理 severity_overrides / framework_hints section 的 key: value 行.

    V2.17 P2-4 拆分: 从 _process_section_content (D=21) 抽出.
    跳过 list 项 (以 - 开头), 只处理 k: v.
    """
    if ":" not in stripped or stripped.startswith("-"):
        return
    key, _, val = stripped.partition(":")
    key = key.strip()
    val = val.strip().strip("'\"")
    if key and val:
        section_data[key] = val


def _apply_rule_field(
    current_rule: dict[str, Any],
    stripped: str,
) -> None:
    """处理 rule 字段 (name/severity/.../ignore_case/multiline).

    V2.17 P2-4 拆分: 从 _process_section_content (D=21) 抽出.
    """
    if ":" not in stripped:
        return
    key, _, val = stripped.partition(":")
    key = key.strip()
    val = val.strip().strip("'\"")
    if key in (
        "id",
        "name",
        "language",
        "severity",
        "category",
        "pattern",
        "message",
        "fix_hint",
        "fix_replacement",
    ):
        current_rule[key] = val
    elif key == "ignore_case" and val == "true":
        current_rule["ignore_case"] = True
    elif key == "multiline" and val == "true":
        current_rule["multiline"] = True


def _process_section_content(
    line: str,
    stripped: str,
    result: dict[str, Any],
    current_rule: dict[str, Any] | None,
    current_section: str | None,
) -> dict[str, Any] | None:
    """Process content within a section (orchestrator).

    V2.17 P2-4 拆分: 从 D=21 / 53 行主函数拆出 3 个 section handler.
    主函数仅负责按 current_section 分发:
    - skip_patterns → _handle_skip_patterns_line
    - severity_overrides / framework_hints → _handle_kv_section_line
    - rule 字段 → _apply_rule_field
    """
    if current_section == "skip_patterns":
        _handle_skip_patterns_line(result, stripped)
    elif current_section in ("severity_overrides", "framework_hints"):
        _handle_kv_section_line(result[current_section], stripped)
    elif current_rule is not None:
        _apply_rule_field(current_rule, stripped)

    return current_rule


__all__ = [
    "_RULE_SECTIONS",
    "_apply_rule_field",
    "_finalize_rule",
    "_handle_kv_section_line",
    "_handle_skip_patterns_line",
    "_load_yaml",
    "_process_line",
    "_process_section_content",
    "_process_top_level_key",
    "_simple_yaml_parse",
]
