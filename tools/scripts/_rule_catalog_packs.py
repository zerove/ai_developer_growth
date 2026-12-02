"""Built-in pack data and helpers for ``tools.scripts.rule_catalog`` (ADR-088 split)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

BUILTIN_PACKS: dict[str, dict[str, Any]] = {
    "security": {
        "name": "Security Rules",
        "description": "Cross-language security anti-patterns",
        "source": "common/security.yml",
        "categories": ["security"],
        "rule_count": 8,
    },
    "python-pack": {
        "name": "Python Best Practices",
        "description": "Python anti-patterns, naming conventions, and complexity rules",
        "source": "languages/python/rules.d/",
        "categories": ["anti_patterns", "naming_conventions", "complexity"],
        "rule_count": 21,
    },
    "typescript-pack": {
        "name": "TypeScript Best Practices",
        "description": "TypeScript anti-patterns, naming conventions, and complexity rules",
        "source": "languages/typescript/rules.d/",
        "categories": ["anti_patterns", "naming_conventions", "complexity"],
        "rule_count": 17,
    },
    "react-pack": {
        "name": "React Anti-patterns",
        "description": "Common React anti-patterns and best practices",
        "source": "frameworks/react/rules.d/",
        "categories": ["anti_patterns"],
        "rule_count": 8,
    },
    "vue-pack": {
        "name": "Vue Anti-patterns",
        "description": "Common Vue anti-patterns and best practices",
        "source": "frameworks/vue/rules.d/",
        "categories": ["anti_patterns"],
        "rule_count": 8,
    },
    "django-pack": {
        "name": "Django Best Practices",
        "description": "Django security, naming, and anti-patterns",
        "source": "frameworks/django/rules.d/",
        "categories": ["anti_patterns", "naming_conventions", "complexity"],
        "rule_count": 22,
    },
    "fastapi-pack": {
        "name": "FastAPI Best Practices",
        "description": "FastAPI anti-patterns, naming, and complexity",
        "source": "frameworks/fastapi/rules.d/",
        "categories": ["anti_patterns", "naming_conventions", "complexity"],
        "rule_count": 18,
    },
    "spring-pack": {
        "name": "Spring Boot Best Practices",
        "description": "Spring Boot anti-patterns and naming conventions",
        "source": "frameworks/spring/rules.d/",
        "categories": ["anti_patterns", "naming_conventions"],
        "rule_count": 16,
    },
    "full": {
        "name": "All Rules",
        "description": "All rules for all languages and frameworks",
        "source": "./",
        "categories": ["anti_patterns", "naming_conventions", "complexity", "security"],
        "rule_count": 350,
    },
}


def _install_pack_file(src: Path, target_dir: Path) -> list[Path]:
    """安装单文件 pack 到 target_dir.

    Args:
        src: 源文件
        target_dir: 目标目录

    Returns:
        [dest_path]
    """
    dest = target_dir / src.name
    shutil.copy2(src, dest)
    return [dest]


def _install_pack_dir(src: Path, target_dir: Path, pack_id: str) -> list[Path]:
    """安装目录 pack 所有 .yml 到 target_dir (重命名加 pack_id 前缀).

    Args:
        src: 源目录
        target_dir: 目标目录
        pack_id: pack ID (用作文件名前缀)

    Returns:
        安装的 dest path 列表
    """
    installed: list[Path] = []
    for yml in src.glob("*.yml"):
        dest = target_dir / f"{pack_id}-{yml.name}"
        shutil.copy2(yml, dest)
        installed.append(dest)
    return installed


def _validate_single_rule(
    yml_name: str,
    rule: dict[str, Any],
    category: str,
) -> tuple[int, list[str]]:
    """校验单条 rule 的必填字段.

    V2.18 P3-6 拆分: 从 validate_rules (C=11) 抽出.
    返回 (rule_count, error_messages) - 即使校验失败, rule_count 仍 +1
    (因为该 rule 存在, 只是字段不全).
    """
    errors: list[str] = []
    if not rule.get("id"):
        errors.append(f"{yml_name}: rule missing 'id'")
    if not rule.get("pattern") and category in ["anti_patterns", "complexity"]:
        errors.append(f"{yml_name}/{rule.get('id', '?')}: missing 'pattern'")
    if not rule.get("message"):
        errors.append(f"{yml_name}/{rule.get('id', '?')}: missing 'message'")
    return 1, errors
