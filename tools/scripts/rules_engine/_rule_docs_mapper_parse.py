"""rule_docs_mapper 解析/关键词提取辅助函数。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_KV_KEYS = ("category", "topic", "domain", "language", "framework")
_KNOWN_YAML_KEYS = ("name", "severity", "category", "pattern", "message", "fix_hint")
_LANG_ALIASES = {
    "py": "python",
    "ts": "typescript",
    "rs": "rust",
    "js": "javascript",
}


def _parse_tags_line(line: str) -> list[str]:
    """解析 tags: 行 (支持 [JSON] 和逗号分隔, 模块级 helper)."""
    tags_part = line[5:].strip()
    if tags_part.startswith("["):
        try:
            tags = json.loads(tags_part)
            return [t if isinstance(t, str) else str(t) for t in tags]
        except json.JSONDecodeError:
            return []
    return [t.strip().strip('"').strip("'") for t in tags_part.split(",") if t.strip()]


def _parse_kv_line(line: str) -> str | None:
    """解析 key: value 行 (仅白名单 key, 模块级 helper)."""
    k, v = line.split(":", 1)
    k = k.strip().lower()
    if k in _KV_KEYS:
        return v.strip().strip('"').strip("'")
    return None


def _extract_frontmatter_keywords(fm_text: str) -> list[str]:
    """Extract keywords from frontmatter."""
    keywords: list[str] = []
    for line in fm_text.split("\n"):
        if line.strip().startswith("tags:"):
            keywords.extend(_parse_tags_line(line))
        elif ":" in line and not line.strip().startswith("#"):
            kw = _parse_kv_line(line)
            if kw is not None:
                keywords.append(kw)
    return keywords


def _extract_title_keywords(content: str) -> list[str]:
    """Extract keywords from titles/headings."""
    keywords: list[str] = []
    for h_match in re.finditer(r"^#{1,3}\s+(.+)$", content, re.MULTILINE):
        title = h_match.group(1).strip().lower()
        keywords.append(title)
        for word in re.findall(r"[a-zA-Z][a-zA-Z0-9_-]+", title):
            if len(word) > 3:
                keywords.append(word.lower())
    return keywords


def _extract_filename_keywords(md_file: Path) -> list[str]:
    """Extract keywords from filename."""
    stem = md_file.stem.lower()
    return re.findall(r"[a-zA-Z][a-zA-Z0-9_-]+", stem)


def _id_part_keywords(parts: list[str]) -> list[str]:
    """规则 ID 分词 + 语言别名扩展。"""
    out: list[str] = []
    for p in parts:
        out.append(p.lower())
        if p.lower() in _LANG_ALIASES:
            out.append(_LANG_ALIASES[p.lower()])
    return out


def _field_keywords(rule_data: dict[str, Any]) -> list[str]:
    """从规则字段提取关键词。"""
    out: list[str] = []
    for field in ("name", "message", "category", "fix_hint"):
        val = rule_data.get(field, "")
        if isinstance(val, str):
            for w in re.findall(r"[a-zA-Z][a-zA-Z0-9_-]+", val):
                if len(w) > 3:
                    out.append(w.lower())
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, str):
                    out.extend(re.findall(r"[a-zA-Z][a-zA-Z0-9_-]+", item.lower()))
    return out


def extract_keywords_from_rule(rule_id: str, rule_data: dict[str, Any]) -> list[str]:
    """从规则中提取关键词，用于匹配文档。"""
    keywords: list[str] = []
    parts = rule_id.replace("-", " ").replace("_", " ").split()
    keywords.extend(_id_part_keywords(parts))
    keywords.extend(_field_keywords(rule_data))
    return list(set(keywords))


def _parse_yaml_line(line: str, current: dict[str, Any] | None) -> tuple[str, dict[str, Any] | None]:
    """解析单行 YAML (返回 action + new_current)."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return "skip", None

    if stripped.startswith("- id:"):
        new_rule: dict[str, Any] = {"id": stripped.split(":", 1)[1].strip()}
        return "new_rule", new_rule

    if current is not None and ":" in stripped and not stripped.startswith("-"):
        key, _, val = stripped.partition(":")
        key = key.strip()
        val = val.strip().strip("'\"")
        if key in _KNOWN_YAML_KEYS:
            current[key] = val
        return "kv", current

    return "skip", None


def _simple_parse_rules(filepath: Path) -> list[dict[str, Any]]:
    """Minimal YAML parser for anti_patterns.yml."""
    rules: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in filepath.read_text(encoding="utf-8").splitlines():
        action, new_current = _parse_yaml_line(line, current)
        if action == "skip":
            continue
        if action == "new_rule":
            if current:
                rules.append(current)
            current = new_current
            continue
        if action == "kv":
            current = new_current
    if current:
        rules.append(current)
    return rules


def _load_rules_from_yml(filepath: Path) -> list[dict[str, Any]]:
    """Load anti-pattern rules from a YAML file."""
    if not filepath.exists():
        return []
    try:
        import yaml

        data = yaml.safe_load(filepath.read_text(encoding="utf-8"))
        return data.get("anti_patterns", []) if data else []
    except ImportError:
        return _simple_parse_rules(filepath)
    except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError, TypeError, AttributeError):  # noqa: BLE001 -- yaml 解析回退边界（ImportError 已单独处理），失败返空列表（含 yaml.YAMLError：PyYAML 解析错误非 ValueError 子类）
        return []


def _load_rules_from_directory(directory: Path, all_rules: dict[str, Any]) -> None:
    """从单目录加载所有 anti_patterns.yml 规则 (模块级 helper, 内部修改 all_rules)."""
    if not directory.exists():
        return
    for lang_dir in sorted(directory.iterdir()):
        if not lang_dir.is_dir():
            continue
        rules_file = lang_dir / "rules.d" / "anti_patterns.yml"
        if not rules_file.exists():
            continue
        for rule in _load_rules_from_yml(rules_file):
            rule_id = rule.get("id", "")
            if rule_id:
                all_rules[rule_id] = rule
