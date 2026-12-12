"""Python 生态解析域混入：pyproject/requirements/poetry.lock/Pipfile.lock 与 dep_spec 解析。

消费须从门面 ``tools.scripts._sc_sbom`` 导入组合类 SBOMGenerator；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from tools.scripts._sc_models import Dependency

logger = logging.getLogger(__name__)


class _SBOMPythonMixin:
    """Python 生态解析域混入：pyproject/requirements/poetry.lock/Pipfile.lock 与 dep_spec 解析。（混入，方法体逐字搬移）。"""

    def _parse_python_deps(self, project_root: Path) -> list[Dependency]:
        """解析 Python 依赖"""
        deps = []

        # 尝试解析 pyproject.toml
        pyproject = project_root / "pyproject.toml"
        if pyproject.exists():
            deps.extend(self._parse_pyproject(pyproject))

        # 尝试解析 requirements.txt
        req_file = project_root / "requirements.txt"
        if req_file.exists():
            deps.extend(self._parse_requirements(req_file))

        # 尝试解析 poetry.lock
        poetry_lock = project_root / "poetry.lock"
        if poetry_lock.exists():
            deps.extend(self._parse_poetry_lock(poetry_lock))

        # 尝试解析 pipenv.lock
        pipenv_lock = project_root / "Pipfile.lock"
        if pipenv_lock.exists():
            deps.extend(self._parse_pipenv_lock(pipenv_lock))

        return deps

    def _parse_pyproject(self, path: Path) -> list[Dependency]:
        """解析 pyproject.toml 依赖 (project.dependencies + tool.poetry.dependencies).

        V2.20 P4-42 拆分: 抽 _parse_project_dependencies + _parse_poetry_dependencies
        收口两个 dep 块解析, 主函数仅 try/except + 调用.
        """
        deps: list[Dependency] = []
        try:
            import tomllib

            with open(path, "rb") as f:
                data = tomllib.load(f)
            deps.extend(self._parse_project_dependencies(data))
            deps.extend(self._parse_poetry_dependencies(data))
        except (OSError, tomllib.TOMLDecodeError, TypeError, AttributeError, ValueError) as e:  # noqa: BLE001 -- 解析 pyproject.toml：文件读取 + tomllib 解析边界
            logger.warning(f"Failed to parse pyproject.toml: {e}")
        return deps

    def _parse_project_dependencies(self, data: dict[str, object]) -> list[Dependency]:
        """解析 [project] dependencies 块.

        Args:
            data: tomllib 解析后的字典

        Returns:
            dependency 列表
        """
        project = data.get("project", {})
        deps: list[Dependency] = []
        for dep_spec in project.get("dependencies", []):  # type: ignore[attr-defined]
            dep = self._parse_dep_spec(dep_spec)
            if dep:
                deps.append(dep)
        return deps

    def _parse_poetry_dependencies(self, data: dict[str, object]) -> list[Dependency]:
        """解析 [tool.poetry] dependencies 块 (排除 python).

        Args:
            data: tomllib 解析后的字典

        Returns:
            dependency 列表
        """
        poetry = data.get("tool", {}).get("poetry", {})  # type: ignore[attr-defined]
        deps: list[Dependency] = []
        for name, spec in poetry.get("dependencies", {}).items():
            if name == "python":
                continue
            dep = self._parse_poetry_dep(name, spec)
            if dep:
                deps.append(dep)
        return deps

    def _parse_requirements(self, path: Path) -> list[Dependency]:
        """解析 requirements.txt.

        V2.20 P4-49 拆分: 抽 _parse_requirements_line 收口单行解析 (strip + 注释守卫 + dep_spec),
        主函数仅 try/except + content 加载 + 遍历.
        """
        deps: list[Dependency] = []
        try:
            content = path.read_text()
            for line in content.splitlines():
                dep = self._parse_requirements_line(line)
                if dep:
                    deps.append(dep)
        except (OSError, UnicodeDecodeError) as e:  # noqa: BLE001 -- 读取 requirements.txt 文本边界
            logger.warning(f"Failed to parse requirements.txt: {e}")
        return deps

    def _parse_requirements_line(self, line: str) -> Dependency | None:
        """解析 requirements.txt 单行 (实例级 helper).

        Args:
            line: 单行文本

        Returns:
            Dependency 对象 (None if 空行/注释)
        """
        line = line.strip()
        if not line or line.startswith("#"):
            return None
        return self._parse_dep_spec(line)

    def _parse_poetry_lock(self, path: Path) -> list[Dependency]:
        deps = []
        try:
            import tomllib

            with open(path, "rb") as f:
                data = tomllib.load(f)

            for pkg in data.get("package", []):
                dep = Dependency(
                    name=pkg.get("name", ""),
                    version=pkg.get("version", ""),
                    ecosystem="pypi",
                    is_direct=True,
                )
                deps.append(dep)
        except (OSError, tomllib.TOMLDecodeError, TypeError, AttributeError, ValueError) as e:  # noqa: BLE001 -- 解析 poetry.lock：tomllib 解析边界
            logger.warning(f"Failed to parse poetry.lock: {e}")
        return deps

    def _parse_pipenv_lock(self, path: Path) -> list[Dependency]:
        deps = []
        try:
            with open(path) as f:
                data = json.load(f)

            for name, info in data.get("default", {}).items():
                version = info.get("version", "").lstrip("==")
                dep = Dependency(
                    name=name,
                    version=version,
                    ecosystem="pypi",
                    is_direct=True,
                )
                deps.append(dep)
        except (OSError, json.JSONDecodeError, TypeError, AttributeError, ValueError) as e:  # noqa: BLE001 -- 解析 Pipfile.lock：json 解析边界
            logger.warning(f"Failed to parse Pipfile.lock: {e}")
        return deps

    def _parse_dep_spec(self, spec: str) -> Dependency | None:
        """解析依赖规格 (包名 + 版本约束)。

        额外保留版本约束符 (">=" / "==" 等): 清单里的 ">=0.23" 只是下界,
        不是可安装版本 (PyPI 上真实版本是 0.23.0), 存在性校验必须区分
        "下界约束" 与 "精确锁定"。
        """
        # 简化解析: package>=1.0, package==1.0, package~=1.0
        match = re.match(r"^([A-Za-z0-9_.-]+)([=<>!~]+.*)?$", spec.strip())
        if match:
            name = match.group(1)
            constraint = match.group(2) or ""
            version = constraint.lstrip("=<>~!") if constraint else ""
            return Dependency(
                name=name,
                version=version,
                ecosystem="pypi",
                specifier=self._extract_specifier(constraint),
            )
        return None

    @staticmethod
    def _extract_specifier(constraint: str) -> str | None:
        """从约束文本里取出比较符 (如 ">=6.0" → ">=")。

        Args:
            constraint: 约束文本 (可能为空)

        Returns:
            比较符; 无比较符时返回 None
        """
        match = re.match(r"^(==|>=|<=|~=|!=|>|<)", constraint)
        return match.group(1) if match else None

    def _parse_poetry_dep(self, name: str, spec: str | dict[str, Any]) -> Dependency | None:
        if isinstance(spec, str):
            return Dependency(name=name, version=spec, ecosystem="pypi")
        elif isinstance(spec, dict):
            return Dependency(name=name, version=spec.get("version", ""), ecosystem="pypi")
        return None
