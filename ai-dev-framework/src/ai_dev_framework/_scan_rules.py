"""规则加载子模块：语言检测与规则文件加载（从 scan 门面迁入）。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

_EXTENSION_MAP: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".rs": "rust",
    ".go": "go",
    ".java": "java",
    ".kt": "kotlin",
    ".scala": "scala",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".c": "cpp",
    ".h": "cpp",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".dart": "dart",
    ".sh": "assembly",
    ".bash": "assembly",
    ".zsh": "assembly",
    ".lua": "lua",
    ".r": "r",
    ".pl": "perl",
    ".pm": "perl",
    ".ex": "elixir",
    ".exs": "elixir",
    ".clj": "clojure",
    ".cljs": "clojure",
    ".hs": "haskell",
    ".zig": "zig",
    ".graphql": "graphql",
    ".gql": "graphql",
    ".ps1": "powershell",
    ".psm1": "powershell",
    ".sql": "sql",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".toml": "toml",
    ".md": "markdown",
    ".vue": "typescript",
    ".svelte": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
}


def _detect_language(filepath: str | Path) -> str | None:
    """根据文件扩展名检测语言"""
    p = Path(filepath)
    return _EXTENSION_MAP.get(p.suffix.lower())


_RULES_HOME = Path(os.environ.get("ADG_HOME", Path.home() / ".config" / "adg"))

# 项目本地规则覆盖 — scan.py 所在项目下的 languages/ 目录
# 注：__file__ 仍在本包目录内（同级子模块），与原 scan.py 位置同级，路径等价。
_script_dir = Path(__file__).resolve().parent.parent.parent
_PROJECT_LANGUAGES = _script_dir / "languages"


def _load_project_rules(lang: str) -> list[dict[str, Any]]:
    """加载项目本地规则覆盖（按 rule ID 覆盖用户级规则）"""
    project_path = _PROJECT_LANGUAGES / lang / "rules.d" / "anti_patterns.yml"
    if project_path.exists():
        return _load_yaml_rules(project_path)
    return []


def _merge_rules_with_overlay(base: list[dict[str, Any]], overlay: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """合并规则列表：overlay 中同 ID 的规则替换 base 中的"""
    result: list[dict[str, Any]] = []
    overlay_ids: set[str] = set()

    for r in overlay:
        rid = r.get("id")
        if rid:
            overlay_ids.add(rid)
            # 替换 base 中同 ID 的规则
            replaced = False
            for i, br in enumerate(result):
                if br.get("id") == rid:
                    result[i] = r
                    replaced = True
                    break
            if not replaced:
                result.append(r)
        else:
            result.append(r)  # 无 ID 的 overlay 规则直接附加

    # 追加未被覆盖的 base 规则
    for r in base:
        rid = r.get("id")
        if rid not in overlay_ids:
            result.append(r)

    return result


def _load_yaml_rules(path: Path) -> list[dict[str, Any]]:
    """加载 YAML 规则文件，返回 anti_patterns 列表"""
    import yaml

    try:
        with open(path) as f:
            data = yaml.safe_load(f)
        if data and isinstance(data, dict):
            return data.get("anti_patterns", [])
        return []
    except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError, TypeError, AttributeError):  # noqa: BLE001 -- 读取规则文件 yaml 解析边界，失败返空列表（含 yaml.YAMLError：PyYAML 解析错误非 ValueError 子类）
        return []


def _superseded_rule_ids(rules: list[dict[str, Any]]) -> set[str]:
    superseded: set[str] = set()
    for rule in rules:
        value = rule.get("supersedes", [])
        if isinstance(value, str):
            superseded.add(value)
        else:
            superseded.update(item for item in value if isinstance(item, str))
    return superseded


def _without_superseded(rules: list[dict[str, Any]], superseded: set[str]) -> list[dict[str, Any]]:
    if not superseded:
        return rules
    return [rule for rule in rules if rule.get("id") not in superseded]


def _load_rules_for_language(lang: str) -> list[dict[str, Any]]:
    """加载指定语言的规则 + 通用规则 + 生成规则 + 项目覆盖"""
    rules: list[dict[str, Any]] = []

    # 1. 语言特有规则
    lang_path = _RULES_HOME / "rules" / "languages" / lang / "rules.d" / "anti_patterns.yml"
    if lang_path.exists():
        rules.extend(_load_yaml_rules(lang_path))

    # 2. 生成规则 (来自 /generate-rules skill)
    generated_path = _RULES_HOME / "rules" / "generated" / lang / "rules.d" / "anti_patterns.yml"
    if generated_path.exists():
        generated_rules = _load_yaml_rules(generated_path)
        if generated_rules:
            rules.extend(generated_rules)

    # 3. 通用安全规则 (跨语言)
    superseded = _superseded_rule_ids(rules)
    security_path = _RULES_HOME / "rules" / "common" / "security.yml"
    if security_path.exists():
        rules.extend(_without_superseded(_load_yaml_rules(security_path), superseded))

    # 4. 通用质量规则 (跨语言)
    superseded = _superseded_rule_ids(rules)
    universal_path = _RULES_HOME / "rules" / "common" / "universal.yml"
    if universal_path.exists():
        rules.extend(_without_superseded(_load_yaml_rules(universal_path), superseded))

    # 5. 项目本地覆盖规则 (按 rule ID 覆盖以上规则)
    project_rules = _load_project_rules(lang)
    if project_rules:
        rules = _merge_rules_with_overlay(rules, project_rules)

    return rules
