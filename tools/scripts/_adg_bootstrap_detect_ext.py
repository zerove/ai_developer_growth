"""adg_bootstrap 扩展名探测辅助（ADR-133 拆分）。"""

from __future__ import annotations

from pathlib import Path

from tools.scripts._adg_bootstrap_constants import SUPPORTED_LANGUAGES as SUPPORTED_LANGUAGES
from tools.scripts._adg_bootstrap_detect import _detect_by_markers as _detect_by_markers


def detect_target_languages(target: Path) -> list[str]:
    """按标记文件探测目标项目的语言组合 (V2.22 P6-6 拆分: 抽 _detect_by_markers + _detect_by_extensions)."""
    markers: dict[str, list[str]] = {
        "python": ["pyproject.toml", "requirements.txt", "setup.py"],
        "go": ["go.mod"],
        "rust": ["Cargo.toml"],
        "java": ["pom.xml", "build.gradle"],
        "kotlin": ["build.gradle.kts"],
        "typescript": [],  # 由扩展名判断
        "javascript": [],
        "ruby": ["Gemfile"],
        "php": ["composer.json"],
        "csharp": [],
        "swift": ["Package.swift"],
        "cpp": ["CMakeLists.txt", "Makefile"],
    }
    found = _detect_by_markers(target, markers)
    found.extend(_detect_by_extensions(target, found))
    return found or ["python"]


def _detect_by_extensions(target: Path, found: list[str]) -> list[str]:
    """按文件扩展名兜底检测 (typescript/javascript/csharp, 模块级 helper).

    Args:
        target: 项目根目录
        found: 已检测到的语言列表 (避免重复)

    Returns:
        新增的语言列表
    """
    ext_map = {".ts": "typescript", ".tsx": "typescript", ".js": "javascript", ".cs": "csharp"}
    new_found: list[str] = []
    for path in target.rglob("*"):
        if path.is_file() and path.suffix.lower() in ext_map:
            lang = ext_map[path.suffix.lower()]
            if lang not in found and lang not in new_found:
                new_found.append(lang)
        if len(found) + len(new_found) >= len(SUPPORTED_LANGUAGES):
            break
    return new_found


__all__ = ["_detect_by_extensions", "_detect_by_markers", "detect_target_languages"]
