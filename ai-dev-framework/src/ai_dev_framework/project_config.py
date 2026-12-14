"""
Jcode Config - 参数化配置系统

适用于任何项目的配置加载和管理。
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._jcode_config_io import _JcodeConfigIOMixin
from ._project_config_types import AgentConfig, ProjectConfig

__all__ = ["AgentConfig", "JcodeConfig", "ProjectConfig", "init_project"]


@dataclass
class JcodeConfig(_JcodeConfigIOMixin):
    """Jcode 完整配置"""

    project: ProjectConfig
    agents: list[AgentConfig] = field(default_factory=list)
    hooks: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "project": {
                "name": self.project.name,
                "type": self.project.type,
                "language": self.project.language,
                "framework": self.project.framework,
                "directories": {
                    "source": self.project.source_dir,
                    "tests": self.project.tests_dir,
                    "docs": self.project.docs_dir,
                    "scripts": self.project.scripts_dir,
                },
                "quality": {
                    "min_test_coverage": self.project.min_test_coverage,
                    "lint_tool": self.project.lint_tool,
                    "type_checker": self.project.type_checker,
                    "security_scanner": self.project.security_scanner,
                },
            },
            "agents": {
                agent.name: {
                    "description": agent.description,
                    "responsibilities": agent.responsibilities,
                    "tools": agent.tools,
                    "triggers": agent.triggers,
                }
                for agent in self.agents
            },
            "hooks": self.hooks,
        }


# 被迁类定义在子模块中，__module__ 指回门面以保全既有导入面语义
ProjectConfig.__module__ = __name__
AgentConfig.__module__ = __name__


def _write_project_md(
    jcode_dir: Path,
    config: JcodeConfig,
    defaults: dict[str, str],
    project_name: str,
    project_type: str,
    language: str,
    framework: str | None,
) -> None:
    """写入 .jcode/PROJECT.md（自 init_project 抽出，内容逐字不变）"""
    (jcode_dir / "PROJECT.md").write_text(
        f"""# {project_name} - jcode Configuration

## Project Info
- **Name**: {project_name}
- **Type**: {project_type}
- **Language**: {language}
- **Framework**: {framework or "N/A"}

## Agent Skills

本项目注册了以下 agent skills:

| Skill | Description |
|-------|-------------|
| code-guardian | 维护代码质量、安全、风格一致性 |
| doc-curator | 维护文档完整性、链接有效性 |

## Quick Commands

```bash
# Lint check
{defaults["lint"]} {config.project.source_dir}

# Run tests
{defaults["test"]} {config.project.tests_dir}

# Security scan
{defaults["security"]} {config.project.source_dir}
```
""",
        encoding="utf-8",
    )


_TOOL_DEFAULTS: dict[str, dict[str, str]] = {
    "python": {
        "lint": "ruff",
        "type": "mypy",
        "test": "pytest",
        "security": "bandit",
    },
    "typescript": {
        "lint": "eslint",
        "type": "tsc",
        "test": "vitest",
        "security": "semgrep",
    },
    "rust": {
        "lint": "clippy",
        "type": "cargo",
        "test": "cargo",
        "security": "cargo-audit",
    },
    "go": {
        "lint": "golangci-lint",
        "type": "go vet",
        "test": "go test",
        "security": "gosec",
    },
}


def _default_agents() -> list[AgentConfig]:
    """init_project 的默认智能体列表（逐字迁移）。"""
    return [
        AgentConfig(
            name="code-guardian",
            description="维护代码质量、安全、风格一致性",
            responsibilities=["lint检查", "测试运行", "安全扫描"],
            tools=["lint", "test", "security"],
            triggers=["on_commit", "on_pr"],
        ),
        AgentConfig(
            name="doc-curator",
            description="维护文档完整性、链接有效性",
            responsibilities=["链接检查", "格式验证", "索引更新"],
            tools=["read", "write", "edit"],
            triggers=["on_merge", "scheduled"],
        ),
    ]


def init_project(
    project_name: str,
    project_type: str = "library",
    language: str = "python",
    framework: str | None = None,
    output_dir: str = ".",
) -> JcodeConfig:
    """
    初始化项目配置

    Args:
        project_name: 项目名称
        project_type: 项目类型 (library, webapp, api, cli, knowledge-base)
        language: 编程语言
        framework: 框架（可选）
        output_dir: 输出目录

    Returns:
        JcodeConfig: 项目配置
    """
    defaults = _TOOL_DEFAULTS.get(language, _TOOL_DEFAULTS["python"])

    config = JcodeConfig(
        project=ProjectConfig(
            name=project_name,
            type=project_type,
            language=language,
            framework=framework,
            lint_tool=defaults["lint"],
            type_checker=defaults.get("type"),
            security_scanner=defaults["security"],
        ),
        agents=_default_agents(),
    )

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    config.save(str(output_path / "jcode.yaml"))

    jcode_dir = output_path / ".jcode"
    jcode_dir.mkdir(exist_ok=True)

    _write_project_md(jcode_dir, config, defaults, project_name, project_type, language, framework)

    return config
