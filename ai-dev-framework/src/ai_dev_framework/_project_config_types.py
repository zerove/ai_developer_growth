"""项目与 Agent 配置数据类（自 project_config 拆分）。"""

from dataclasses import dataclass, field


@dataclass
class ProjectConfig:
    """项目配置"""

    name: str
    type: str  # library, webapp, api, cli, knowledge-base
    language: str
    framework: str | None = None

    # 目录结构
    source_dir: str = "src"
    tests_dir: str = "tests"
    docs_dir: str = "docs"
    scripts_dir: str = "scripts"

    # 质量门禁
    min_test_coverage: int = 70
    lint_tool: str = "ruff"
    type_checker: str | None = None
    security_scanner: str = "bandit"


@dataclass
class AgentConfig:
    """Agent 配置"""

    name: str
    description: str
    responsibilities: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    triggers: list[str] = field(default_factory=list)
