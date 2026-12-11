"""ADR-096 真源模块（自 _common 按区段迁出，纯搬运）。

`_common` 为其转发壳；本模块只依赖标准库与 `_paths`。
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.scripts._common_paths import rules_dir


def discover_languages(args: argparse.Namespace) -> list[str]:
    """Discover languages to process based on args.

    Public version of `_discover_languages` from validate_rule_tests.py +
    generate_fixes.py. Both files used identical 5-line implementations.
    """
    if args.all:
        langs_dir = rules_dir() / "languages"
        return sorted(d.name for d in langs_dir.iterdir() if d.is_dir() and (d / "rules.d").exists())
    return [args.lang]


EXCLUDE_DIRS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    "venv",
    ".venv",
    "dist",
    "build",
}


EXTENSION_MAP: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mjs": "javascript",
    ".rs": "rust",
    ".go": "go",
    ".java": "java",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".cs": "csharp",
    ".fs": "csharp",
    ".vb": "csharp",
    ".php": "php",
    ".rb": "ruby",
    ".swift": "swift",
    ".scala": "scala",
    ".dart": "dart",
    ".lua": "lua",
    ".hs": "haskell",
    ".lhs": "haskell",
    ".clj": "clojure",
    ".cljs": "clojure",
    ".cljc": "clojure",
    ".r": "r",
    ".R": "r",
    ".pl": "perl",
    ".pm": "perl",
    ".ps1": "powershell",
    ".psm1": "powershell",
    ".zig": "zig",
    ".c": "cpp",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".h": "cpp",
    ".hpp": "cpp",
    ".m": "matlab",
    ".f90": "fortran",
    ".f95": "fortran",
    ".f": "fortran",
    ".for": "fortran",
    ".graphql": "graphql",
    ".gql": "graphql",
    ".asm": "assembly",
    ".s": "assembly",
    ".S": "assembly",
    ".nasm": "assembly",
    ".ex": "elixir",
    ".exs": "elixir",
}


def detect_language(filepath: Path) -> str | None:
    """Detect language from file extension."""
    return EXTENSION_MAP.get(filepath.suffix.lower())


detect_language_from_file = detect_language


RULE_ID_PREFIXES: dict[str, str] = {
    "assembly": "asm",
    "clojure": "clj",
    "cpp": "cpp",
    "csharp": "cs",
    "dart": "dt",
    "elixir": "ex",
    "fortran": "for",
    "go": "go",
    "graphql": "gql",
    "haskell": "hs",
    "java": "java",
    "javascript": "js",
    "kotlin": "kt",
    "lua": "lua",
    "matlab": "mcl",
    "perl": "pl",
    "php": "php",
    "powershell": "ps",
    "python": "py",
    "r": "r",
    "ruby": "rb",
    "rust": "rs",
    "scala": "sc",
    "swift": "sw",
    "typescript": "ts",
    "zig": "zig",
}


def rule_id_prefix(language: str) -> str:
    """Return the canonical rule-ID prefix for a language.

    Unknown languages fall back to their first two characters, preserving the
    previous best-effort behavior for callers outside the supported set.
    """
    normalized = language.strip().lower()
    return RULE_ID_PREFIXES.get(normalized, normalized[:2])


SUPPORTED_EXTENSIONS = set(EXTENSION_MAP.keys())
