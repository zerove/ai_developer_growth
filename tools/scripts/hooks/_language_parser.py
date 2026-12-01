"""Hooks 工具的多语言参数解析。"""

from __future__ import annotations

from tools.scripts.language_registry import Language


def _parse_languages(lang_str: str) -> list[Language]:
    """解析逗号分隔的语言字符串。"""
    languages = []
    for part in lang_str.split(","):
        part = part.strip()
        if part:
            try:
                languages.append(Language(part.lower()))
            except ValueError:
                # 尝试别名
                from tools.scripts.language_registry import LANGUAGE_ALIASES

                if part.lower() in LANGUAGE_ALIASES:
                    languages.append(LANGUAGE_ALIASES[part.lower()])
                else:
                    print(f"  ⚠️  未知语言: {part}，跳过")
    return languages
