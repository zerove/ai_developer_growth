"""语言工具链数据分片。"""

from ._lang_types import Language, LanguageToolchain, ToolConfig

PHP_TOOLCHAIN = LanguageToolchain(
    language=Language.PHP,
    version=">=8.1",
    runtime="php",
    extensions=[".php", ".phtml", ".php8"],
    package_manager="composer",
    lock_file="composer.lock",
    entry_patterns=["public/index.php", "bin/console", "artisan"],
    test_patterns=["tests/**/*Test.php", "**/*Test.php"],
    config_patterns=["composer.json", "phpstan.neon", "psalm.xml", ".php-cs-fixer.php"],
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
        command="php-cs-fixer",
        args=["fix", "--dry-run", "--diff"],
        fix_args=["fix"],
        config_file=".php-cs-fixer.php",
        install_hint="composer require --dev friendsofphp/php-cs-fixer",
    ),
    lint=ToolConfig(
        command="phpstan",
        args=["analyse", "--level=5"],
        config_file="phpstan.neon",
        install_hint="composer require --dev phpstan/phpstan",
    ),
    typecheck=ToolConfig(
        command="psalm",
        args=["--show-info=true"],
        config_file="psalm.xml",
        install_hint="composer require --dev vimeo/psalm",
    ),
    test=ToolConfig(
        command="phpunit",
        args=["--coverage-text"],
        coverage_args=["--coverage-clover", "coverage.xml"],
        install_hint="composer require --dev phpunit/phpunit",
    ),
    security=ToolConfig(
        command="composer",
        args=["audit"],
    ),
    deps=ToolConfig(
        command="composer",
        args=["outdated", "--direct"],
    ),
    docs=ToolConfig(
        command="phpdoc",
        args=["run"],
        install_hint="composer require --dev phpdocumentor/phpdocumentor",
    ),
    build=ToolConfig(
        command="composer",
        args=["install", "--no-dev", "--optimize-autoloader"],
    ),
    package=ToolConfig(
        command="composer",
        args=["archive", "--format=zip"],
    ),
)

SWIFT_TOOLCHAIN = LanguageToolchain(
    language=Language.SWIFT,
    version=">=5.7",
    runtime="swift",
    extensions=[".swift"],
    package_manager="swiftpm",
    lock_file="Package.resolved",
    entry_patterns=["Sources/**/main.swift", "main.swift"],
    test_patterns=["Tests/**/*Tests.swift"],
    config_patterns=["Package.swift", ".swiftlint.yml"],
    default_paths={"src": "Sources", "tests": "Tests", "docs": "Documentation"},
    default_thresholds={"coverage_overall": 70, "naming_style": "camelCase"},
    format=ToolConfig(
        command="swiftformat",
        args=["."],
        check_args=["--lint"],
        config_file=".swiftformat",
        install_hint="brew install swiftformat",
    ),
    lint=ToolConfig(
        command="swiftlint",
        args=["lint"],
        fix_args=["autocorrect"],
        config_file=".swiftlint.yml",
        install_hint="brew install swiftlint",
    ),
    typecheck=ToolConfig(
        command="swift",
        args=["build", "--dry-run"],
        install_hint="xcode-select --install",
    ),
    test=ToolConfig(
        command="swift",
        args=["test", "--parallel"],
        coverage_args=["test", "--enable-code-coverage"],
        install_hint="xcode-select --install",
    ),
    security=ToolConfig(
        command="swift",
        args=["package", "show-dependencies", "--format", "json"],
        install_hint="xcode-select --install",
    ),
    build=ToolConfig(
        command="swift",
        args=["build", "-c", "release"],
    ),
    package=ToolConfig(
        command="swift",
        args=["package", "archive-source"],
    ),
)

KOTLIN_TOOLCHAIN = LanguageToolchain(
    language=Language.KOTLIN,
    version=">=1.9",
    runtime="jvm",
    extensions=[".kt", ".kts"],
    package_manager="gradle",
    lock_file="gradle.lockfile",
    entry_patterns=["src/main/kotlin/**/Main.kt", "src/main/kotlin/**/main.kt"],
    test_patterns=["src/test/**/*Test.kt", "src/test/**/*Spec.kt"],
    config_patterns=["build.gradle.kts", "settings.gradle.kts", "gradle.properties", "ktlint.yml", "detekt.yml"],
    default_paths={"src": "src/main/kotlin", "tests": "src/test/kotlin", "docs": "docs"},
    default_thresholds={"coverage_overall": 70, "naming_style": "camelCase"},
    format=ToolConfig(
        command="ktlint",
        args=["--format"],
        check_args=[],
        config_file="ktlint.yml",
        install_hint="https://github.com/pinterest/ktlint",
    ),
    lint=ToolConfig(
        command="detekt",
        args=["--config", "detekt.yml"],
        config_file="detekt.yml",
        install_hint="https://detekt.dev/",
    ),
    typecheck=ToolConfig(
        command="kotlinc",
        args=["-Xlint"],
        install_hint="https://kotlinlang.org/docs/command-line.html",
    ),
    test=ToolConfig(
        command="./gradlew",
        args=["test"],
        coverage_args=["jacocoTestReport"],
        install_hint="https://gradle.org/",
    ),
    security=ToolConfig(
        command="./gradlew",
        args=["dependencyCheckAnalyze"],
        install_hint="https://owasp.org/www-project-dependency-check/",
    ),
    build=ToolConfig(
        command="./gradlew",
        args=["build", "-x", "test"],
    ),
    package=ToolConfig(
        command="./gradlew",
        args=["jar"],
    ),
)
