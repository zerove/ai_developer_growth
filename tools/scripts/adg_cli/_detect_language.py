"""语言探测域（detect.py 拆分）：项目语言统计与单文件语言探测。

由门面 detect.py 再导出全部符号；``detect_language`` 的实现经门面解析
框架探测（``_detect_framework``/``_check_config_markers``），以保住测试对
门面 ``detect_language`` 与框架子探测的属性替换面。

``detect_language`` 本体见本模块 ``_detect_language_impl``（逐字搬移，
内部互调改走门面解析点）；门面 ``detect_language`` 为本模块的转发分发器。
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from typing import Any

from tools.scripts._common import EXTENSION_MAP
from tools.scripts._common import detect_language as _common_detect_language
from tools.scripts.adg_cli._detect_resolver import _facade
from tools.scripts.adg_cli._paths import MAX_FILES, is_skipped_dir

CONFIG_MARKERS: dict[str, str | None] = {
    "pyproject.toml": "python",
    "setup.py": "python",
    "requirements.txt": "python",
    "Cargo.toml": "rust",
    "go.mod": "go",
    "package.json": None,  # could be JS or TS
    "tsconfig.json": "typescript",
    "pom.xml": "java",
    "build.gradle": "java",
    "build.gradle.kts": "kotlin",
    "Gemfile": "ruby",
    "composer.json": "php",
    "CMakeLists.txt": "cpp",
    "build.sbt": "scala",
}


def _check_config_markers(dirpath: Path) -> dict[str, Any] | None:
    """检查 CONFIG_MARKERS 配置文件 (package.json 特殊处理 ts/js 区分, 模块级 helper).

    Args:
        dirpath: 扫描根目录

    Returns:
        result 字典, 无配置命中返回 None
    """
    for config_file, lang in CONFIG_MARKERS.items():
        if not (dirpath / config_file).exists():
            continue
        if config_file == "package.json":
            lang = "typescript" if (dirpath / "tsconfig.json").exists() else "javascript"
        return {
            "language": lang or "unknown",
            "framework": _facade()._detect_framework(dirpath, lang),
            "confidence": 0.9,
        }
    return None


def _count_extension_languages(dirpath: Path) -> Counter[str]:
    """按文件扩展名统计语言 (跳过 SKIP_DIRS, 模块级 helper).

    Args:
        dirpath: 扫描根目录

    Returns:
        Counter[language] = count
    """
    counter: Counter[str] = Counter()
    count = 0
    for filepath in dirpath.rglob("*"):
        if count >= MAX_FILES:
            break
        if not filepath.is_file():
            continue
        try:
            rel_parts = filepath.relative_to(dirpath).parts[:-1]
        except ValueError:
            rel_parts = ()
        if any(is_skipped_dir(part) for part in rel_parts):
            continue
        suffix = filepath.suffix.lower()
        if suffix in EXTENSION_MAP:
            counter[EXTENSION_MAP[suffix]] += 1
            count += 1
    return counter


def _detect_language_impl(dirpath: Path) -> dict[str, Any]:
    """Detect primary language and framework (V2.21 P5-24 拆分: 抽 _check_config_markers + _count_extension_languages)."""
    result: dict[str, Any] = {
        "language": "unknown",
        "framework": None,
        "confidence": 0.0,
    }

    # 1. Check config files
    config_result = _facade()._check_config_markers(dirpath)
    if config_result is not None:
        return config_result

    # 2. Count file extensions
    counter = _facade()._count_extension_languages(dirpath)
    if not counter:
        return result

    total = sum(counter.values())
    primary, primary_count = counter.most_common(1)[0]
    result["language"] = primary
    result["confidence"] = round(primary_count / total, 2)
    result["framework"] = _facade()._detect_framework(dirpath, primary)
    return result


def _detect_language_from_file(filepath: Path) -> str | None:
    """Detect language from a single file extension (ADR-092: 委托 _common.detect_language)."""
    return _common_detect_language(filepath)


def detect_language(dirpath: Path) -> dict[str, Any]:
    """转发分发器：经门面解析 ``detect_language`` 当前属性后调用（保替身面）。

    门面属性为本函数自身时直调 ``_detect_language_impl``，避免自递归；
    测试 ``patch("tools.scripts.adg_cli.detect.detect_language")`` 替换
    门面属性后，外部模块在导入时绑定的本函数对象调用即到达替身。
    """
    facade = sys.modules.get("tools.scripts.adg_cli.detect")
    if facade is not None:
        current = getattr(facade, "detect_language", None)
        if current is not None and current is not detect_language:
            return current(dirpath)
    return _detect_language_impl(dirpath)


__all__ = [
    "CONFIG_MARKERS",
    "_check_config_markers",
    "_count_extension_languages",
    "_detect_language_from_file",
    "_detect_language_impl",
    "detect_language",
]
