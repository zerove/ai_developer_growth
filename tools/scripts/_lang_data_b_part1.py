"""语言工具链数据分片。"""

from ._lang_types import Language, LanguageToolchain, ToolConfig

SCALA_TOOLCHAIN = LanguageToolchain(
    language=Language.SCALA,
    version=">=3.3",
    runtime="jvm",
    extensions=[".scala", ".sc"],
    package_manager="sbt",
    lock_file="build.sbt.lock",
    entry_patterns=["src/main/scala/**/Main.scala"],
    test_patterns=["src/test/**/*Spec.scala", "src/test/**/*Test.scala"],
    config_patterns=["build.sbt", "project/build.properties", "scalafmt.conf"],
    default_paths={"src": "src/main/scala", "tests": "src/test/scala", "docs": "docs"},
    default_thresholds={"coverage_overall": 70, "naming_style": "camelCase"},
    format=ToolConfig(
        command="scalafmt",
        args=["--test"],
        fix_args=[],
        config_file="scalafmt.conf",
        install_hint="https://scalameta.org/scalafmt/",
    ),
    lint=ToolConfig(
        command="scalafix",
        args=["--check"],
        fix_args=["--rules"],
        install_hint="https://scalacenter.github.io/scalafix/",
    ),
    typecheck=ToolConfig(
        command="sbt",
        args=["compile"],
    ),
    test=ToolConfig(
        command="sbt",
        args=["test"],
        coverage_args=["coverage", "test", "coverageReport"],
        install_hint="https://www.scala-sbt.org/",
    ),
    security=ToolConfig(
        command="sbt",
        args=["dependencyCheck"],
        install_hint="https://owasp.org/www-project-dependency-check/",
    ),
    build=ToolConfig(
        command="sbt",
        args=["assembly"],
    ),
    package=ToolConfig(
        command="sbt",
        args=["package"],
    ),
)

DART_TOOLCHAIN = LanguageToolchain(
    language=Language.DART,
    version=">=3.0",
    runtime="dart",
    extensions=[".dart"],
    package_manager="pub",
    lock_file="pubspec.lock",
    entry_patterns=["bin/main.dart", "lib/main.dart"],
    test_patterns=["test/**/*_test.dart"],
    config_patterns=["pubspec.yaml", "analysis_options.yaml"],
    default_paths={"src": "lib", "tests": "test", "docs": "docs"},
    default_thresholds={"coverage_overall": 80, "naming_style": "camelCase"},
    format=ToolConfig(
        command="dart",
        args=["format", "--set-exit-if-changed", "."],
        fix_args=["format", "."],
        install_hint="https://dart.dev/get-dart",
    ),
    lint=ToolConfig(
        command="dart",
        args=["analyze", "--fatal-infos"],
        config_file="analysis_options.yaml",
        install_hint="https://dart.dev/get-dart",
    ),
    typecheck=ToolConfig(
        command="dart",
        args=["analyze"],
        config_file="analysis_options.yaml",
    ),
    test=ToolConfig(
        command="dart",
        args=["test", "--reporter=expanded"],
        coverage_args=["test", "--coverage=coverage"],
        install_hint="https://dart.dev/get-dart",
    ),
    security=ToolConfig(
        command="dart",
        args=["pub", "deps", "--style=compact"],
        install_hint="https://dart.dev/get-dart",
    ),
    build=ToolConfig(
        command="dart",
        args=["compile", "exe", "bin/main.dart"],
    ),
    package=ToolConfig(
        command="dart",
        args=["pub", "publish", "--dry-run"],
    ),
)

ZIG_TOOLCHAIN = LanguageToolchain(
    language=Language.ZIG,
    version=">=0.11",
    runtime="zig",
    extensions=[".zig"],
    package_manager="zig",
    lock_file="zig.lock",
    entry_patterns=["src/main.zig", "src/root.zig"],
    test_patterns=["src/**/*_test.zig", "tests/**/*.zig"],
    config_patterns=["build.zig", "build.zig.zon"],
    default_paths={"src": "src", "tests": "tests", "docs": "docs"},
    default_thresholds={"coverage_overall": 70, "naming_style": "snake_case"},
    format=ToolConfig(
        command="zig",
        args=["fmt", "--check", "src"],
        fix_args=["fmt", "src"],
        install_hint="https://ziglang.org/download/",
    ),
    lint=ToolConfig(
        command="zig",
        args=["build", "check"],
        config_file="build.zig",
    ),
    typecheck=ToolConfig(
        command="zig",
        args=["build", "check"],
        config_file="build.zig",
    ),
    test=ToolConfig(
        command="zig",
        args=["test", "--summary", "all"],
        coverage_args=["test", "--coverage"],
        config_file="build.zig",
    ),
    security=ToolConfig(
        command="zig",
        args=["build", "check"],
        config_file="build.zig",
    ),
    build=ToolConfig(
        command="zig",
        args=["build", "-Doptimize=ReleaseFast"],
        config_file="build.zig",
    ),
    package=ToolConfig(
        command="zig",
        args=["build", "install"],
        config_file="build.zig",
    ),
)

ELIXIR_TOOLCHAIN = LanguageToolchain(
    language=Language.ELIXIR,
    version=">=1.15",
    runtime="beam",
    extensions=[".ex", ".exs", ".eex", ".leex"],
    package_manager="mix",
    lock_file="mix.lock",
    entry_patterns=["lib/**/application.ex", "mix.exs"],
    test_patterns=["test/**/*_test.exs"],
    config_patterns=["mix.exs", ".formatter.exs", "credo_config.exs"],
    default_paths={"src": "lib", "tests": "test", "docs": "docs"},
    default_thresholds={"coverage_overall": 80, "naming_style": "snake_case"},
    format=ToolConfig(
        command="mix",
        args=["format", "--check-formatted"],
        fix_args=["format"],
        config_file=".formatter.exs",
        install_hint="mix archive.install hex mix_format",
    ),
    lint=ToolConfig(
        command="mix",
        args=["credo", "--strict"],
        config_file="credo_config.exs",
        install_hint="mix archive.install hex credo",
    ),
    typecheck=ToolConfig(
        command="mix",
        args=["dialyzer"],
        install_hint="mix archive.install hex dialyxir",
    ),
    test=ToolConfig(
        command="mix",
        args=["test", "--trace"],
        coverage_args=["test", "--cover"],
        install_hint="https://elixir-lang.org/install.html",
    ),
    security=ToolConfig(
        command="mix",
        args=["deps.audit"],
        install_hint="mix archive.install hex mix_audit",
    ),
    build=ToolConfig(
        command="mix",
        args=["compile", "--warnings-as-errors"],
    ),
    package=ToolConfig(
        command="mix",
        args=["hex.publish"],
    ),
)
