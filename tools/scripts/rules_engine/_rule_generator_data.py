"""规则生成纯数据。"""

from __future__ import annotations

KNOWN_LANGUAGES: dict[str, str] = {
    "python": "Python",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "rust": "Rust",
    "go": "Go",
    "java": "Java",
    "kotlin": "Kotlin",
    "csharp": "C#",
    "cpp": "C++",
    "c": "C",
    "ruby": "Ruby",
    "php": "PHP",
    "swift": "Swift",
    "dart": "Dart",
    "scala": "Scala",
    "elixir": "Elixir",
    "clojure": "Clojure",
    "haskell": "Haskell",
    "lua": "Lua",
    "zig": "Zig",
    "mojo": "Mojo",
    "solidity": "Solidity",
    "r": "R",
    "matlab": "MATLAB",
    "perl": "Perl",
    "powershell": "PowerShell",
    "assembly": "Assembly",
    "fortran": "Fortran",
    "graphql": "GraphQL",
    "toml": "TOML",
    "markdown": "Markdown",
    "yaml": "YAML",
    "json": "JSON",
}

LANGUAGE_EXTENSIONS: dict[str, list[str]] = {
    "python": [".py", ".pyi", ".pyx"],
    "javascript": [".js", ".jsx", ".mjs", ".cjs"],
    "typescript": [".ts", ".tsx"],
    "rust": [".rs"],
    "go": [".go"],
    "java": [".java"],
    "kotlin": [".kt", ".kts"],
    "csharp": [".cs"],
    "cpp": [".cpp", ".cxx", ".cc", ".hpp"],
    "c": [".c", ".h"],
    "ruby": [".rb"],
    "php": [".php"],
    "swift": [".swift"],
    "dart": [".dart"],
    "scala": [".scala"],
    "elixir": [".ex", ".exs"],
    "clojure": [".clj", ".cljs"],
    "haskell": [".hs"],
    "lua": [".lua"],
    "zig": [".zig"],
    "mojo": [".mojo", ".🔥"],
    "solidity": [".sol"],
    "r": [".r", ".R"],
    "matlab": [".m"],
    "perl": [".pl", ".pm"],
    "powershell": [".ps1", ".psm1"],
    "assembly": [".asm", ".s"],
    "fortran": [".f", ".f90", ".f95"],
    "graphql": [".graphql", ".gql"],
    "toml": [".toml"],
    "markdown": [".md"],
    "yaml": [".yml", ".yaml"],
    "json": [".json"],
}

_EXT_TO_LANG = {ext: lang for lang, exts in LANGUAGE_EXTENSIONS.items() for ext in exts}

RULE_TEMPLATE = """\
language: {language}
version: '>=1.0'
config_version: '1.0'
generated_by: ai-dev-framework
description: >
  Auto-generated quality rules for {language}.
  These rules detect common anti-patterns, security issues,
  and code quality problems specific to {language}.

anti_patterns:
{patterns}
"""
