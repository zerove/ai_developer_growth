"""JCode 初始化预设语言模板。"""

from __future__ import annotations

# 预设语言模板
LANGUAGE_TEMPLATES: dict[str, object] = {
    "python": {
        "primary": "python",
        "version": ">=3.11",
        "runtime": "cpython",
        "paths": {
            "src": "src",
            "tests": "tests",
            "docs": "docs",
            "config": "config",
            "scripts": "scripts",
        },
        "tools": {
            "format": {"command": "ruff", "args": ["format"], "check_args": ["format", "--check"]},
            "lint": {"command": "ruff", "args": ["check"], "fix_args": ["check", "--fix"]},
            "typecheck": {"command": "mypy", "args": ["--config-file", "pyproject.toml", "src"]},
            "test": {
                "command": "pytest",
                "args": ["-v", "--tb=short"],
                "coverage_args": ["--cov=src", "--cov-report=term-missing", "--cov-report=xml"],
            },
            "security": {"command": "bandit", "args": ["-r", "src", "-f", "json", "-o", "bandit-report.json"]},
            "deps": {"command": "pip-audit", "args": ["--desc"]},
            "docs": {"command": "sphinx-build", "args": ["-b", "html", "docs", "docs/_build"]},
        },
        "thresholds": {
            "coverage": {"overall": 60, "per_file": 50},
            "complexity": {"cyclomatic": 10, "cognitive": 15},
            "naming": {"style": "snake_case"},
        },
    },
    "typescript": {
        "primary": "typescript",
        "version": ">=5.0",
        "runtime": "node",
        "paths": {
            "src": "src",
            "tests": "tests",
            "docs": "docs",
            "config": "config",
        },
        "tools": {
            "format": {"command": "prettier", "args": ["--write"], "check_args": ["--check"]},
            "lint": {"command": "eslint", "args": ["."], "fix_args": [".", "--fix"]},
            "typecheck": {"command": "tsc", "args": ["--noEmit"]},
            "test": {"command": "vitest", "args": ["run"], "coverage_args": ["run", "--coverage"]},
            "security": {"command": "npm", "args": ["audit", "--json"]},
            "deps": {"command": "npm", "args": ["outdated", "--json"]},
            "docs": {"command": "typedoc", "args": ["--out", "docs/api", "src"]},
        },
        "thresholds": {
            "coverage": {"overall": 70, "per_file": 60},
            "complexity": {"cyclomatic": 10},
            "naming": {"style": "camelCase"},
        },
    },
    "rust": {
        "primary": "rust",
        "version": ">=1.70",
        "runtime": "rustc",
        "paths": {
            "src": "src",
            "tests": "tests",
            "docs": "docs",
            "examples": "examples",
            "benches": "benches",
        },
        "tools": {
            "format": {"command": "rustfmt", "args": [], "check_args": ["--check"]},
            "lint": {"command": "cargo", "args": ["clippy", "--all-targets", "--all-features", "--", "-D", "warnings"]},
            "typecheck": {"command": "cargo", "args": ["check", "--all-targets"]},
            "test": {"command": "cargo", "args": ["test", "--all-targets"], "coverage_args": ["llvm-cov", "--html"]},
            "security": {"command": "cargo", "args": ["audit"]},
            "deps": {"command": "cargo", "args": ["outdated"]},
            "docs": {"command": "cargo", "args": ["doc", "--no-deps", "--document-private-items"]},
        },
        "thresholds": {
            "coverage": {"overall": 70},
            "complexity": {"cyclomatic": 15},
            "naming": {"style": "snake_case"},
        },
    },
    "go": {
        "primary": "go",
        "version": ">=1.21",
        "runtime": "go",
        "paths": {
            "src": ".",
            "tests": ".",
            "docs": "docs",
            "cmd": "cmd",
            "internal": "internal",
            "pkg": "pkg",
        },
        "tools": {
            "format": {"command": "gofmt", "args": ["-w", "."], "check_args": ["-l", "."]},
            "lint": {"command": "golangci-lint", "args": ["run"], "fix_args": ["run", "--fix"]},
            "typecheck": {"command": "go", "args": ["vet", "./..."]},
            "test": {
                "command": "go",
                "args": ["test", "-v", "./..."],
                "coverage_args": ["test", "-coverprofile=coverage.out", "./..."],
            },
            "security": {"command": "gosec", "args": ["./..."]},
            "deps": {"command": "go", "args": ["list", "-m", "-u", "all"]},
            "docs": {"command": "go", "args": ["doc", "./..."]},
        },
        "thresholds": {
            "coverage": {"overall": 70},
            "complexity": {"cyclomatic": 10},
            "naming": {"style": "camelCase"},
        },
    },
    "java": {
        "primary": "java",
        "version": ">=17",
        "runtime": "jvm",
        "paths": {
            "src": "src/main",
            "tests": "src/test",
            "docs": "docs",
        },
        "tools": {
            "format": {"command": "google-java-format", "args": ["--replace"]},
            "lint": {"command": "spotbugs", "args": ["-textui"]},
            "typecheck": {"command": "javac", "args": ["-Xlint:all"]},
            "test": {"command": "mvn", "args": ["test"], "coverage_args": ["test", "jacoco:report"]},
            "security": {"command": "mvn", "args": ["org.owasp:dependency-check-maven:check"]},
            "deps": {"command": "mvn", "args": ["versions:display-dependency-updates"]},
            "docs": {"command": "mvn", "args": ["javadoc:javadoc"]},
        },
        "thresholds": {
            "coverage": {"overall": 70},
            "complexity": {"cyclomatic": 10},
            "naming": {"style": "camelCase"},
        },
    },
}

# 预设项目模板
PROJECT_TEMPLATES: dict[str, dict[str, object]] = {
    "web": {
        "description": "Web 应用项目 (前端 + 后端)",
        "languages": ["typescript", "python"],
        "primary": "typescript",
        "secondary": ["python"],
    },
    "api": {
        "description": "REST/gRPC API 服务",
        "languages": ["go", "python"],
        "primary": "go",
        "secondary": ["python"],
    },
    "cli": {
        "description": "命令行工具",
        "languages": ["rust", "go", "python"],
        "primary": "rust",
        "secondary": ["go", "python"],
    },
    "library": {
        "description": "库/包开发",
        "languages": ["python", "typescript", "rust"],
        "primary": "python",
        "secondary": ["typescript", "rust"],
    },
    "data": {
        "description": "数据科学/ML 项目",
        "languages": ["python", "sql", "r"],
        "primary": "python",
        "secondary": ["sql", "r"],
    },
    "fullstack": {
        "description": "全栈应用",
        "languages": ["typescript", "python", "rust"],
        "primary": "typescript",
        "secondary": ["python", "rust"],
    },
}
