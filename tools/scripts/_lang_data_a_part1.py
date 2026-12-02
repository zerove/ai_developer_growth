"""语言工具链数据分片。"""

from ._lang_types import Language, LanguageToolchain, ToolConfig

PYTHON_TOOLCHAIN = LanguageToolchain(
    language=Language.PYTHON,
    version=">=3.11",
    runtime="cpython",
    extensions=[".py", ".pyi", ".pyx", ".pxd", ".pxi"],
    package_manager="pip",
    lock_file="requirements.lock",
    entry_patterns=["main.py", "app.py", "run.py", "cli.py", "__main__.py"],
    test_patterns=["test_*.py", "*_test.py", "tests/**/*.py"],
    config_patterns=["pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "Pipfile", "poetry.lock"],
    default_paths={
        "src": "src",
        "tests": "tests",
        "docs": "docs",
        "config": "config",
        "scripts": "scripts",
    },
    default_thresholds={
        "coverage_overall": 60,
        "coverage_per_file": 50,
        "complexity_cyclomatic": 10,
        "complexity_cognitive": 15,
        "naming_style": "snake_case",
    },
    format=ToolConfig(
        command="ruff",
        args=["format"],
        check_args=["format", "--check"],
        config_file="pyproject.toml",
        install_hint="pip install ruff",
    ),
    lint=ToolConfig(
        command="ruff",
        args=["check"],
        fix_args=["check", "--fix"],
        config_file="pyproject.toml",
        install_hint="pip install ruff",
    ),
    typecheck=ToolConfig(
        command="mypy",
        args=["--config-file", "pyproject.toml", "tools/scripts"],
        config_file="pyproject.toml",
        install_hint="pip install mypy",
    ),
    test=ToolConfig(
        command="pytest",
        args=["-v", "--tb=short"],
        coverage_args=["--cov", "--cov-report=term-missing", "--cov-report=xml"],
        config_file="pyproject.toml",
        install_hint="pip install pytest pytest-cov",
    ),
    security=ToolConfig(
        command="bandit",
        args=["-r", ".", "-f", "json", "-o", "bandit-report.json", "-c", "pyproject.toml", "--severity-level", "high"],
        config_file="pyproject.toml",
        install_hint="pip install bandit",
    ),
    deps=ToolConfig(
        command="pip-audit",
        args=["--desc"],
        install_hint="pip install pip-audit",
    ),
    docs=ToolConfig(
        command="sphinx-build",
        args=["-b", "html", "docs", "docs/_build"],
        config_file="docs/conf.py",
        install_hint="pip install sphinx",
    ),
    build=ToolConfig(
        command="python",
        args=["-m", "build"],
        install_hint="pip install build",
    ),
    package=ToolConfig(
        command="pip",
        args=["install", "-e", "."],
        install_hint="pip install pip",
    ),
)

TYPESCRIPT_TOOLCHAIN = LanguageToolchain(
    language=Language.TYPESCRIPT,
    version=">=5.0",
    runtime="node",
    extensions=[".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"],
    package_manager="npm",
    lock_file="package-lock.json",
    entry_patterns=["main.ts", "index.ts", "app.ts", "cli.ts"],
    test_patterns=["**/*.test.ts", "**/*.spec.ts", "**/__tests__/**/*.ts"],
    config_patterns=["tsconfig.json", "package.json", "eslint.config.js", "prettier.config.js"],
    default_paths={
        "src": "src",
        "tests": "tests",
        "docs": "docs",
        "config": "config",
    },
    default_thresholds={
        "coverage_overall": 70,
        "coverage_per_file": 60,
        "complexity_cyclomatic": 10,
        "naming_style": "camelCase",
    },
    format=ToolConfig(
        command="prettier",
        args=["--write"],
        check_args=["--check"],
        config_file="prettier.config.js",
        install_hint="npm install -D prettier",
    ),
    lint=ToolConfig(
        command="eslint",
        args=["."],
        fix_args=[".", "--fix"],
        config_file="eslint.config.js",
        install_hint="npm install -D eslint",
    ),
    typecheck=ToolConfig(
        command="tsc",
        args=["--noEmit"],
        config_file="tsconfig.json",
        install_hint="npm install -D typescript",
    ),
    test=ToolConfig(
        command="vitest",
        args=["run"],
        coverage_args=["run", "--coverage"],
        config_file="vitest.config.ts",
        install_hint="npm install -D vitest @vitest/coverage-v8",
    ),
    security=ToolConfig(
        command="npm",
        args=["audit", "--json"],
        install_hint="npm install -D npm-audit",
    ),
    deps=ToolConfig(
        command="npm",
        args=["outdated", "--json"],
        install_hint="npm install -D npm-outdated",
    ),
    docs=ToolConfig(
        command="typedoc",
        args=["--out", "docs/api", "src"],
        config_file="typedoc.json",
        install_hint="npm install -D typedoc",
    ),
    build=ToolConfig(
        command="tsc",
        args=[],
        config_file="tsconfig.json",
    ),
    package=ToolConfig(
        command="npm",
        args=["pack"],
    ),
)

JAVASCRIPT_TOOLCHAIN = LanguageToolchain(
    language=Language.JAVASCRIPT,
    version=">=18.0",
    runtime="node",
    extensions=[".js", ".jsx", ".mjs", ".cjs"],
    package_manager="npm",
    lock_file="package-lock.json",
    entry_patterns=["main.js", "index.js", "app.js", "cli.js"],
    test_patterns=["**/*.test.js", "**/*.spec.js", "**/__tests__/**/*.js"],
    config_patterns=["package.json", "eslint.config.js", "prettier.config.js"],
    default_paths={
        "src": "src",
        "tests": "tests",
        "docs": "docs",
    },
    default_thresholds={
        "coverage_overall": 70,
        "naming_style": "camelCase",
    },
    format=ToolConfig(
        command="prettier",
        args=["--write"],
        check_args=["--check"],
        config_file="prettier.config.js",
        install_hint="npm install -D prettier",
    ),
    lint=ToolConfig(
        command="eslint",
        args=["."],
        fix_args=[".", "--fix"],
        config_file="eslint.config.js",
        install_hint="npm install -D eslint",
    ),
    test=ToolConfig(
        command="vitest",
        args=["run"],
        coverage_args=["run", "--coverage"],
        config_file="vitest.config.js",
        install_hint="npm install -D vitest @vitest/coverage-v8",
    ),
    security=ToolConfig(
        command="npm",
        args=["audit", "--json"],
    ),
    deps=ToolConfig(
        command="npm",
        args=["outdated", "--json"],
    ),
    docs=ToolConfig(
        command="jsdoc",
        args=["-c", "jsdoc.json"],
        config_file="jsdoc.json",
        install_hint="npm install -D jsdoc",
    ),
    build=ToolConfig(
        command="npm",
        args=["run", "build"],
    ),
    package=ToolConfig(
        command="npm",
        args=["pack"],
    ),
)
