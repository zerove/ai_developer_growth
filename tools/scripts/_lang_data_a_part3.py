"""语言工具链数据分片。"""

from ._lang_types import Language, LanguageToolchain, ToolConfig

CPP_TOOLCHAIN = LanguageToolchain(
    language=Language.CPP,
    version=">=17",
    runtime="native",
    extensions=[".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".hxx"],
    package_manager="conan",
    lock_file="conan.lock",
    entry_patterns=["src/main.cpp", "src/main.c", "app.cpp"],
    test_patterns=["test/**/*.cpp", "**/*_test.cpp", "**/*Test.cpp"],
    config_patterns=["CMakeLists.txt", "meson.build", "Makefile", "conanfile.txt", "vcpkg.json"],
    default_paths={
        "src": "src",
        "tests": "test",
        "docs": "docs",
        "include": "include",
    },
    default_thresholds={
        "coverage_overall": 60,
        "complexity_cyclomatic": 15,
        "naming_style": "snake_case",
    },
    format=ToolConfig(
        command="clang-format",
        args=["-i"],
        check_args=["--dry-run", "-Werror"],
        config_file=".clang-format",
        install_hint="apt install clang-format",
    ),
    lint=ToolConfig(
        command="clang-tidy",
        args=["-p", "build"],
        config_file=".clang-tidy",
        install_hint="apt install clang-tidy",
    ),
    typecheck=ToolConfig(
        command="cppcheck",
        args=["--enable=all", "--std=c++17"],
        install_hint="apt install cppcheck",
    ),
    test=ToolConfig(
        command="ctest",
        args=["--output-on-failure"],
        coverage_args=["--coverage"],
        install_hint="apt install cmake lcov",
    ),
    security=ToolConfig(
        command="flawfinder",
        args=["."],
        install_hint="pip install flawfinder",
    ),
    build=ToolConfig(
        command="cmake",
        args=["--build", "build", "--config", "Release"],
    ),
    package=ToolConfig(
        command="cpack",
        args=["-G", "TGZ"],
    ),
)

CSHARP_TOOLCHAIN = LanguageToolchain(
    language=Language.CSHARP,
    version=">=8.0",
    runtime="clr",
    extensions=[".cs", ".fs", ".vb"],
    package_manager="nuget",
    lock_file="packages.lock.json",
    entry_patterns=["**/Program.cs", "**/Main.cs"],
    test_patterns=["**/*Tests.cs", "**/*Test.cs", "**/*.Tests.cs"],
    config_patterns=["*.csproj", "*.sln", "Directory.Build.props", "nuget.config"],
    default_paths={
        "src": "src",
        "tests": "tests",
        "docs": "docs",
    },
    default_thresholds={
        "coverage_overall": 70,
        "complexity_cyclomatic": 10,
        "naming_style": "PascalCase",
    },
    format=ToolConfig(
        command="dotnet",
        args=["format", "--verify-no-changes"],
        fix_args=["format"],
        install_hint="dotnet tool install -g dotnet-format",
    ),
    lint=ToolConfig(
        command="dotnet",
        args=["build", "--no-restore", "/p:WarningLevel=4", "/p:TreatWarningsAsErrors=true"],
    ),
    typecheck=ToolConfig(
        command="dotnet",
        args=["build", "--no-restore"],
    ),
    test=ToolConfig(
        command="dotnet",
        args=["test", "--no-build", "--logger:trx"],
        coverage_args=["test", "--collect:XPlat Code Coverage"],
    ),
    security=ToolConfig(
        command="dotnet",
        args=["list", "package", "--vulnerable", "--include-transitive"],
    ),
    deps=ToolConfig(
        command="dotnet",
        args=["list", "package", "--outdated"],
    ),
    docs=ToolConfig(
        command="dotnet",
        args=["doc", "build"],
    ),
    build=ToolConfig(
        command="dotnet",
        args=["build", "--configuration", "Release"],
    ),
    package=ToolConfig(
        command="dotnet",
        args=["pack", "--configuration", "Release"],
    ),
)

RUBY_TOOLCHAIN = LanguageToolchain(
    language=Language.RUBY,
    version=">=3.0",
    runtime="ruby",
    extensions=[".rb", ".rake", ".gemspec"],
    package_manager="bundler",
    lock_file="Gemfile.lock",
    entry_patterns=["bin/*", "exe/*", "main.rb"],
    test_patterns=["spec/**/*_spec.rb", "test/**/*_test.rb"],
    config_patterns=["Gemfile", ".rubocop.yml", "Rakefile", ".ruby-version"],
    default_paths={
        "src": "lib",
        "tests": "spec",
        "docs": "docs",
    },
    default_thresholds={
        "coverage_overall": 80,
        "naming_style": "snake_case",
    },
    format=ToolConfig(
        command="rubocop",
        args=["-a"],
        check_args=["--dry-run"],
        config_file=".rubocop.yml",
        install_hint="gem install rubocop",
    ),
    lint=ToolConfig(
        command="rubocop",
        args=[],
        fix_args=["-a"],
        config_file=".rubocop.yml",
    ),
    typecheck=ToolConfig(
        command="sorbet",
        args=[],
        config_file="sorbet/config",
        install_hint="gem install sorbet",
    ),
    test=ToolConfig(
        command="rspec",
        args=[],
        coverage_args=["--format", "RspecJunitFormatter", "--out", "coverage.xml"],
        install_hint="gem install rspec simplecov",
    ),
    security=ToolConfig(
        command="bundler-audit",
        args=["--update"],
        install_hint="gem install bundler-audit",
    ),
    deps=ToolConfig(
        command="bundle",
        args=["outdated"],
    ),
    docs=ToolConfig(
        command="yard",
        args=["doc"],
        install_hint="gem install yard",
    ),
    build=ToolConfig(
        command="gem",
        args=["build", "*.gemspec"],
    ),
    package=ToolConfig(
        command="gem",
        args=["push", "*.gem"],
    ),
)
