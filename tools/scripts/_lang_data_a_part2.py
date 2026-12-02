"""语言工具链数据分片。"""

from ._lang_types import Language, LanguageToolchain, ToolConfig

RUST_TOOLCHAIN = LanguageToolchain(
    language=Language.RUST,
    version=">=1.70",
    runtime="rustc",
    extensions=[".rs"],
    package_manager="cargo",
    lock_file="Cargo.lock",
    entry_patterns=["src/main.rs", "src/bin/*.rs"],
    test_patterns=["tests/*.rs", "src/**/*_test.rs"],
    config_patterns=["Cargo.toml", "rustfmt.toml", "clippy.toml"],
    default_paths={
        "src": "src",
        "tests": "tests",
        "docs": "docs",
        "examples": "examples",
        "benches": "benches",
    },
    default_thresholds={
        "coverage_overall": 70,
        "complexity_cyclomatic": 15,
        "naming_style": "snake_case",
    },
    format=ToolConfig(
        command="rustfmt",
        args=["--check"],
        fix_args=[],
        config_file="rustfmt.toml",
        install_hint="rustup component add rustfmt",
    ),
    lint=ToolConfig(
        command="cargo",
        args=["clippy", "--all-targets", "--all-features", "--", "-D", "warnings"],
        config_file="clippy.toml",
        install_hint="rustup component add clippy",
    ),
    typecheck=ToolConfig(
        command="cargo",
        args=["check", "--all-targets"],
    ),
    test=ToolConfig(
        command="cargo",
        args=["test", "--all-targets"],
        coverage_args=["llvm-cov", "--html"],
        install_hint="cargo install cargo-llvm-cov",
    ),
    security=ToolConfig(
        command="cargo",
        args=["audit"],
        install_hint="cargo install cargo-audit",
    ),
    deps=ToolConfig(
        command="cargo",
        args=["outdated"],
        install_hint="cargo install cargo-outdated",
    ),
    docs=ToolConfig(
        command="cargo",
        args=["doc", "--no-deps", "--document-private-items"],
    ),
    build=ToolConfig(
        command="cargo",
        args=["build", "--release"],
    ),
    package=ToolConfig(
        command="cargo",
        args=["package"],
    ),
)

GO_TOOLCHAIN = LanguageToolchain(
    language=Language.GO,
    version=">=1.21",
    runtime="go",
    extensions=[".go"],
    package_manager="go mod",
    lock_file="go.sum",
    entry_patterns=["main.go", "cmd/**/main.go"],
    test_patterns=["**/*_test.go"],
    config_patterns=["go.mod", "go.sum", "golangci.yml"],
    default_paths={
        "src": ".",
        "tests": ".",
        "docs": "docs",
        "cmd": "cmd",
        "internal": "internal",
        "pkg": "pkg",
    },
    default_thresholds={
        "coverage_overall": 70,
        "complexity_cyclomatic": 10,
        "naming_style": "camelCase",
    },
    format=ToolConfig(
        command="gofmt",
        args=["-l", "."],
        fix_args=["-w", "."],
        install_hint="go install golang.org/x/tools/cmd/gofmt@latest",
    ),
    lint=ToolConfig(
        command="golangci-lint",
        args=["run"],
        fix_args=["run", "--fix"],
        config_file="golangci.yml",
        install_hint="go install github.com/golangci/golangci-lint/cmd/golangci-lint@latest",
    ),
    typecheck=ToolConfig(
        command="go",
        args=["vet", "./..."],
    ),
    test=ToolConfig(
        command="go",
        args=["test", "-v", "./..."],
        coverage_args=["test", "-coverprofile=coverage.out", "./..."],
    ),
    security=ToolConfig(
        command="gosec",
        args=["./..."],
        install_hint="go install github.com/securego/gosec/v2/cmd/gosec@latest",
    ),
    deps=ToolConfig(
        command="go",
        args=["list", "-m", "-u", "all"],
    ),
    docs=ToolConfig(
        command="go",
        args=["doc", "./..."],
    ),
    build=ToolConfig(
        command="go",
        args=["build", "./..."],
    ),
    package=ToolConfig(
        command="go",
        args=["mod", "tidy"],
    ),
)

JAVA_TOOLCHAIN = LanguageToolchain(
    language=Language.JAVA,
    version=">=17",
    runtime="jvm",
    extensions=[".java", ".kt", ".groovy", ".scala"],
    package_manager="maven",
    lock_file="pom.xml",
    entry_patterns=["src/main/java/**/Main.java", "src/main/kotlin/**/Main.kt"],
    test_patterns=["src/test/**/*Test.java", "src/test/**/*Spec.kt"],
    config_patterns=["pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle"],
    default_paths={
        "src": "src/main",
        "tests": "src/test",
        "docs": "docs",
    },
    default_thresholds={
        "coverage_overall": 70,
        "complexity_cyclomatic": 10,
        "naming_style": "camelCase",
    },
    format=ToolConfig(
        command="google-java-format",
        args=["--dry-run"],
        fix_args=["--replace"],
        install_hint="https://github.com/google/google-java-format",
    ),
    lint=ToolConfig(
        command="spotbugs",
        args=["-textui"],
        install_hint="https://spotbugs.github.io/",
    ),
    typecheck=ToolConfig(
        command="javac",
        args=["-Xlint:all"],
    ),
    test=ToolConfig(
        command="mvn",
        args=["test"],
        coverage_args=["test", "jacoco:report"],
    ),
    security=ToolConfig(
        command="mvn",
        args=["org.owasp:dependency-check-maven:check"],
    ),
    deps=ToolConfig(
        command="mvn",
        args=["versions:display-dependency-updates"],
    ),
    docs=ToolConfig(
        command="mvn",
        args=["javadoc:javadoc"],
    ),
    build=ToolConfig(
        command="mvn",
        args=["package", "-DskipTests"],
    ),
    package=ToolConfig(
        command="mvn",
        args=["install", "-DskipTests"],
    ),
)
