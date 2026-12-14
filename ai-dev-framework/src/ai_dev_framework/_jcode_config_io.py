"""JcodeConfig 的 IO 方法混入类（自 project_config 拆出）。"""

import json
from pathlib import Path
from typing import Any, TypeVar

from ._project_config_types import AgentConfig, ProjectConfig

_SelfT = TypeVar("_SelfT", bound="_JcodeConfigIOMixin")


class _JcodeConfigIOMixin:
    """IO 混入：load/save 及其辅助实现，逐字迁移自原 JcodeConfig。"""

    # 仅供类型检查：具体类提供 project 字段与 to_dict，运行时由子类满足
    project: ProjectConfig

    def to_dict(self) -> dict[str, Any]:  # pragma: no cover - 由子类实现
        raise NotImplementedError

    @classmethod
    def load(cls: type[_SelfT], config_path: str) -> _SelfT:
        """从文件加载配置"""
        path = Path(config_path)

        if path.suffix in (".yaml", ".yml"):
            return cls._load_yaml(path)
        elif path.suffix == ".json":
            return cls._load_json(path)
        else:
            raise ValueError(f"Unsupported config format: {path.suffix}")

    @classmethod
    def _load_yaml(cls: type[_SelfT], path: Path) -> _SelfT:
        """加载 YAML 配置"""
        try:
            import yaml

            with open(path) as f:
                data = yaml.safe_load(f)
        except ImportError:
            data = cls._parse_yaml_simple(path)

        return cls._from_dict(data)

    @classmethod
    def _load_json(cls: type[_SelfT], path: Path) -> _SelfT:
        """加载 JSON 配置"""
        with open(path) as f:
            data = json.load(f)
        return cls._from_dict(data)

    @classmethod
    def _from_dict(cls: type[_SelfT], data: dict[str, Any]) -> _SelfT:
        """从字典创建配置"""
        project_data = data.get("project", {})
        project = ProjectConfig(
            name=project_data.get("name", "unknown"),
            type=project_data.get("type", "library"),
            language=project_data.get("language", "python"),
            framework=project_data.get("framework"),
            source_dir=project_data.get("directories", {}).get("source", "src"),
            tests_dir=project_data.get("directories", {}).get("tests", "tests"),
            docs_dir=project_data.get("directories", {}).get("docs", "docs"),
            scripts_dir=project_data.get("directories", {}).get("scripts", "scripts"),
            min_test_coverage=project_data.get("quality", {}).get("min_test_coverage", 70),
            lint_tool=project_data.get("quality", {}).get("lint_tool", "ruff"),
            type_checker=project_data.get("quality", {}).get("type_checker"),
            security_scanner=project_data.get("quality", {}).get("security_scanner", "bandit"),
        )

        agents = []
        for agent_name, agent_data in data.get("agents", {}).items():
            if isinstance(agent_data, dict):
                agents.append(
                    AgentConfig(
                        name=agent_name,
                        description=agent_data.get("description", ""),
                        responsibilities=agent_data.get("responsibilities", []),
                        tools=agent_data.get("tools", []),
                        triggers=agent_data.get("triggers", []),
                    )
                )

        return cls(  # type: ignore[call-arg]
            project=project,
            agents=agents,
            hooks=data.get("hooks", {}),
        )

    @classmethod
    def _parse_yaml_simple(cls, path: Path) -> dict[str, Any]:
        """简单 YAML 解析（无 PyYAML 依赖）"""
        data = {}
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and ":" in line:
                    key, _, value = line.partition(":")
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if value:
                        data[key] = value
        return data

    def save(self, config_path: str) -> None:
        """保存配置到文件"""
        path = Path(config_path)
        data = self.to_dict()

        if path.suffix == ".json":
            with open(path, "w") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        elif path.suffix in (".yaml", ".yml"):
            with open(path, "w") as f:
                f.write("# Jcode Project Configuration\n")
                f.write("project:\n")
                f.write(f'  name: "{self.project.name}"\n')
                f.write(f'  type: "{self.project.type}"\n')
                f.write(f'  language: "{self.project.language}"\n')
                if self.project.framework:
                    f.write(f'  framework: "{self.project.framework}"\n')
                f.write("  directories:\n")
                f.write(f'    source: "{self.project.source_dir}"\n')
                f.write(f'    tests: "{self.project.tests_dir}"\n')
                f.write(f'    docs: "{self.project.docs_dir}"\n')
                f.write("  quality:\n")
                f.write(f"    min_test_coverage: {self.project.min_test_coverage}\n")
                f.write(f'    lint_tool: "{self.project.lint_tool}"\n')
        else:
            raise ValueError(f"Unsupported config format: {path.suffix}")
