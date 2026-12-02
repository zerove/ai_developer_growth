"""语言工具链数据分片。"""

from ._lang_types import Language, LanguageToolchain, ToolConfig

CLOJURE_TOOLCHAIN = LanguageToolchain(
    language=Language.CLOJURE,
    version=">=1.11",
    runtime="jvm",
    extensions=[".clj", ".cljs", ".cljc", ".edn"],
    package_manager="clojure",
    lock_file="deps.edn",
    entry_patterns=["src/**/core.clj", "src/**/main.clj"],
    test_patterns=["test/**/*_test.clj", "test/**/*_spec.clj"],
    config_patterns=["deps.edn", "shadow-cljs.edn", "cljfmt.edn"],
    default_paths={"src": "src", "tests": "test", "docs": "docs"},
    default_thresholds={"coverage_overall": 70, "naming_style": "kebab-case"},
    format=ToolConfig(
        command="cljfmt",
        args=["check"],
        fix_args=["fix"],
        config_file="cljfmt.edn",
        install_hint="https://github.com/weavejester/cljfmt",
    ),
    lint=ToolConfig(
        command="clj-kondo",
        args=["--lint", "src"],
        config_file=".clj-kondo/config.edn",
        install_hint="https://github.com/clj-kondo/clj-kondo",
    ),
    typecheck=ToolConfig(
        command="clojure",
        args=["-M:check"],
        install_hint="https://clojure.org/guides/getting_started",
    ),
    test=ToolConfig(
        command="clojure",
        args=["-M:test"],
        coverage_args=["-M:test", "--coverage"],
        install_hint="https://clojure.org/guides/getting_started",
    ),
    security=ToolConfig(
        command="clojure",
        args=["-M:audit"],
        install_hint="https://github.com/clj-commons/antiquarian",
    ),
    build=ToolConfig(
        command="clojure",
        args=["-M:build"],
    ),
    package=ToolConfig(
        command="clojure",
        args=["-M:jar"],
    ),
)

HASKELL_TOOLCHAIN = LanguageToolchain(
    language=Language.HASKELL,
    version=">=9.6",
    runtime="ghc",
    extensions=[".hs", ".lhs", ".cabal"],
    package_manager="cabal",
    lock_file="cabal.project.freeze",
    entry_patterns=["app/Main.hs", "src/Main.hs"],
    test_patterns=["test/**/*Spec.hs", "test/**/*Test.hs"],
    config_patterns=["*.cabal", "cabal.project", "hlint.yaml", "ormolu.yaml"],
    default_paths={"src": "src", "tests": "test", "app": "app", "docs": "docs"},
    default_thresholds={"coverage_overall": 70, "naming_style": "camelCase"},
    format=ToolConfig(
        command="ormolu",
        args=["--mode", "check"],
        fix_args=["--mode", "inplace"],
        config_file="ormolu.yaml",
        install_hint="cabal install ormolu",
    ),
    lint=ToolConfig(
        command="hlint",
        args=["."],
        config_file="hlint.yaml",
        install_hint="cabal install hlint",
    ),
    typecheck=ToolConfig(
        command="cabal",
        args=["build", "--dry-run"],
        install_hint="https://www.haskell.org/cabal/",
    ),
    test=ToolConfig(
        command="cabal",
        args=["test", "--test-show-details=direct"],
        coverage_args=["test", "--enable-coverage"],
        install_hint="https://www.haskell.org/cabal/",
    ),
    security=ToolConfig(
        command="cabal",
        args=["outdated"],
        install_hint="cabal install cabal-outdated",
    ),
    build=ToolConfig(
        command="cabal",
        args=["build", "all"],
    ),
    package=ToolConfig(
        command="cabal",
        args=["sdist"],
    ),
)

FSHARP_TOOLCHAIN = LanguageToolchain(
    language=Language.FSHARP,
    version=">=8.0",
    runtime="dotnet",
    extensions=[".fs", ".fsx", ".fsi"],
    package_manager="nuget",
    lock_file="paket.lock",
    entry_patterns=["src/**/Program.fs", "src/**/main.fs"],
    test_patterns=["tests/**/*Tests.fs", "tests/**/*Spec.fs"],
    config_patterns=["*.fsproj", "*.sln", "paket.dependencies", "paket.lock"],
    default_paths={"src": "src", "tests": "tests", "docs": "docs"},
    default_thresholds={"coverage_overall": 70, "naming_style": "PascalCase"},
    format=ToolConfig(
        command="dotnet",
        args=["format", "--verify-no-changes"],
        fix_args=["format"],
        install_hint="dotnet tool install -g fantomas-tool",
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
    build=ToolConfig(
        command="dotnet",
        args=["build", "--configuration", "Release"],
    ),
    package=ToolConfig(
        command="dotnet",
        args=["pack", "--configuration", "Release"],
    ),
)

LUA_TOOLCHAIN = LanguageToolchain(
    language=Language.LUA,
    version=">=5.4",
    runtime="lua",
    extensions=[".lua"],
    package_manager="luarocks",
    lock_file="lua-lock.json",
    entry_patterns=["main.lua", "init.lua", "src/main.lua"],
    test_patterns=["spec/**/*_spec.lua", "test/**/*_test.lua"],
    config_patterns=[".luacheckrc", "lua.toml", "rockspec"],
    default_paths={"src": "src", "tests": "spec", "docs": "docs"},
    default_thresholds={"coverage_overall": 70, "naming_style": "snake_case"},
    format=ToolConfig(
        command="stylua",
        args=["--check"],
        fix_args=[],
        config_file="stylua.toml",
        install_hint="cargo install stylua",
    ),
    lint=ToolConfig(
        command="luacheck",
        args=["."],
        config_file=".luacheckrc",
        install_hint="luarocks install luacheck",
    ),
    typecheck=ToolConfig(
        command="lua-language-server",
        args=["--check"],
        install_hint="https://github.com/LuaLS/lua-language-server",
    ),
    test=ToolConfig(
        command="busted",
        args=["-v"],
        coverage_args=["-c"],
        install_hint="luarocks install busted",
    ),
    security=ToolConfig(
        command="luarocks",
        args=["list", "--porcelain"],
        install_hint="https://luarocks.org/",
    ),
    build=ToolConfig(
        command="luarocks",
        args=["make"],
        install_hint="https://luarocks.org/",
    ),
    package=ToolConfig(
        command="luarocks",
        args=["pack"],
        install_hint="https://luarocks.org/",
    ),
)

SQL_TOOLCHAIN = LanguageToolchain(
    language=Language.SQL,
    version="ansi",
    runtime="postgres",
    extensions=[".sql", ".ddl", ".dml"],
    package_manager="none",
    lock_file="",
    entry_patterns=["migrations/*.sql", "schema.sql"],
    test_patterns=["test/**/*.sql", "tests/**/*.sql"],
    config_patterns=[".sqlfluff", "sqlfluff.cfg"],
    default_paths={"src": "migrations", "tests": "test", "docs": "docs"},
    default_thresholds={"coverage_overall": 50, "naming_style": "snake_case"},
    format=ToolConfig(
        command="sqlfluff",
        args=["fix"],
        check_args=["lint"],
        config_file=".sqlfluff",
        install_hint="pip install sqlfluff",
    ),
    lint=ToolConfig(
        command="sqlfluff",
        args=["lint"],
        config_file=".sqlfluff",
        install_hint="pip install sqlfluff",
    ),
    typecheck=ToolConfig(
        command="sqlfluff",
        args=["parse"],
        config_file=".sqlfluff",
    ),
    test=ToolConfig(
        command="pg_prove",
        args=["-v"],
        install_hint="https://github.com/theory/pg_prove",
    ),
    security=ToolConfig(
        command="sqlfluff",
        args=["lint", "--rules", "security"],
        config_file=".sqlfluff",
    ),
    build=ToolConfig(
        command="true",
        args=[],
    ),
    package=ToolConfig(
        command="true",
        args=[],
    ),
)
