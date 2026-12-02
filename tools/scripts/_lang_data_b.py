"""语言工具链注册表 - 内置工具链定义 (后半: Scala → SQL) 与映射表"""

from ._lang_data_a import (
    CPP_TOOLCHAIN,
    CSHARP_TOOLCHAIN,
    GO_TOOLCHAIN,
    JAVA_TOOLCHAIN,
    JAVASCRIPT_TOOLCHAIN,
    KOTLIN_TOOLCHAIN,
    PHP_TOOLCHAIN,
    PYTHON_TOOLCHAIN,
    RUBY_TOOLCHAIN,
    RUST_TOOLCHAIN,
    SWIFT_TOOLCHAIN,
    TYPESCRIPT_TOOLCHAIN,
)
from ._lang_data_b_maps import EXTENSION_MAP as EXTENSION_MAP
from ._lang_data_b_maps import LANGUAGE_ALIASES as LANGUAGE_ALIASES
from ._lang_data_b_part1 import DART_TOOLCHAIN as DART_TOOLCHAIN
from ._lang_data_b_part1 import ELIXIR_TOOLCHAIN as ELIXIR_TOOLCHAIN
from ._lang_data_b_part1 import SCALA_TOOLCHAIN as SCALA_TOOLCHAIN
from ._lang_data_b_part1 import ZIG_TOOLCHAIN as ZIG_TOOLCHAIN
from ._lang_data_b_part2 import CLOJURE_TOOLCHAIN as CLOJURE_TOOLCHAIN
from ._lang_data_b_part2 import FSHARP_TOOLCHAIN as FSHARP_TOOLCHAIN
from ._lang_data_b_part2 import HASKELL_TOOLCHAIN as HASKELL_TOOLCHAIN
from ._lang_data_b_part2 import LUA_TOOLCHAIN as LUA_TOOLCHAIN
from ._lang_data_b_part2 import SQL_TOOLCHAIN as SQL_TOOLCHAIN
from ._lang_types import Language as Language
from ._lang_types import LanguageToolchain as LanguageToolchain
from ._lang_types import ToolConfig as ToolConfig

_SHELL_FILES = (
    r"find . -type f \( -name '*.sh' -o -name '*.bash' -o -name '*.zsh' \) "
    r"-not -path './.git/*' -not -path './.venv/*' -not -path './node_modules/*' -print0"
)


def _shell_cmd(tool: str, tail: str) -> str:
    """构造 shell 工具调用：先确认工具存在, 再对脚本文件列表执行。

    工具缺失时**显式失败**（exit 127 + 明确提示）, 不让 xargs 抛出
    "No such file or directory" 这种难以定位的错误。
    """
    return (
        f"command -v {tool} >/dev/null 2>&1 || "
        f'{{ echo "{tool} 未安装, shell 检查无法执行 (安装后重试)"; exit 127; }}; '
        f"{_SHELL_FILES} | xargs -0 -r {tail}"
    )


SHELL_TOOLCHAIN = LanguageToolchain(
    language=Language.SHELL,
    version=">=5.0",
    runtime="bash",
    extensions=[".sh", ".bash", ".zsh", ".fish"],
    package_manager="none",
    lock_file="",
    entry_patterns=["*.sh", "scripts/*.sh", "bin/*"],
    test_patterns=["test/**/*_test.sh", "tests/**/*_test.sh"],
    config_patterns=[".shellcheckrc", ".bash_aliases"],
    default_paths={"src": "scripts", "tests": "test", "docs": "docs"},
    default_thresholds={"coverage_overall": 50, "naming_style": "snake_case"},
    format=ToolConfig(
        command="bash",
        args=["-c", _shell_cmd("shfmt", "shfmt -d")],
        fix_args=["-c", _shell_cmd("shfmt", "shfmt -w")],
        config_file=".shfmtrc",
        install_hint="go install mvdan.cc/sh/v3/cmd/shfmt@latest",
    ),
    lint=ToolConfig(
        command="bash",
        args=["-c", _shell_cmd("shellcheck", "shellcheck -x -S warning")],
        config_file=".shellcheckrc",
        install_hint="apt install shellcheck",
    ),
    typecheck=ToolConfig(
        command="bash",
        args=["-c", _shell_cmd("bash", "bash -n")],
        install_hint="apt install bash",
    ),
    test=ToolConfig(
        command="bash",
        args=[
            "-c",
            "if compgen -G 'test/*_test.sh' >/dev/null 2>&1; then bats test; else echo 'no bats tests found'; fi",
        ],
        coverage_args=[],
        install_hint="apt install bats",
    ),
    security=ToolConfig(
        command="bash",
        args=["-c", _shell_cmd("shellcheck", "shellcheck -x -S error")],
        config_file=".shellcheckrc",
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


BUILTIN_TOOLCHAINS: dict[Language, LanguageToolchain] = {
    Language.PYTHON: PYTHON_TOOLCHAIN,
    Language.TYPESCRIPT: TYPESCRIPT_TOOLCHAIN,
    Language.JAVASCRIPT: JAVASCRIPT_TOOLCHAIN,
    Language.RUST: RUST_TOOLCHAIN,
    Language.GO: GO_TOOLCHAIN,
    Language.JAVA: JAVA_TOOLCHAIN,
    Language.CPP: CPP_TOOLCHAIN,
    Language.CSHARP: CSHARP_TOOLCHAIN,
    Language.RUBY: RUBY_TOOLCHAIN,
    Language.PHP: PHP_TOOLCHAIN,
    Language.SWIFT: SWIFT_TOOLCHAIN,
    Language.KOTLIN: KOTLIN_TOOLCHAIN,
    Language.SCALA: SCALA_TOOLCHAIN,
    Language.DART: DART_TOOLCHAIN,
    Language.ZIG: ZIG_TOOLCHAIN,
    Language.ELIXIR: ELIXIR_TOOLCHAIN,
    Language.CLOJURE: CLOJURE_TOOLCHAIN,
    Language.HASKELL: HASKELL_TOOLCHAIN,
    Language.FSHARP: FSHARP_TOOLCHAIN,
    Language.LUA: LUA_TOOLCHAIN,
    Language.SHELL: SHELL_TOOLCHAIN,
    Language.SQL: SQL_TOOLCHAIN,
}
