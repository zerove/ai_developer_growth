"""收集入口与去重域混入：generate_from_* 编排、全部生态收集与依赖去重。

消费须从门面 ``tools.scripts._sc_sbom`` 导入组合类 SBOMGenerator；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tools.scripts._sc_models import SBOM, Dependency


class _SBOMCollectMixin:
    """收集入口与去重域混入：generate_from_* 编排、全部生态收集与依赖去重。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        # 类型检查期声明：其他域解析入口，运行期无属性（ADR-101）。
        def _parse_python_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_npm_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_cargo_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_go_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_maven_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_gradle_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_gemfile_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_composer_deps(self, project_root: Path) -> list[Dependency]: ...
        def _parse_nuget_deps(self, project_root: Path) -> list[Dependency]: ...

    def __init__(self) -> None:
        pass

    def generate_from_python(self, project_root: Path) -> SBOM:
        """从 Python 项目生成 SBOM"""
        sbom = SBOM()
        sbom.name = project_root.name

        # 读取 pyproject.toml 或 requirements.txt
        deps = self._parse_python_deps(project_root)
        for dep in deps:
            sbom.packages.append(dep)

        # 添加关系
        for i, dep in enumerate(sbom.packages):
            sbom.relationships.append(
                {
                    "spdxElementId": f"SPDXRef-Package-{i}",
                    "relationshipType": "DEPENDS_ON",
                    "relatedSpdxElement": "SPDXRef-Package-ROOT",
                }
            )

        return sbom

    def _collect_all_dependencies(self, project_root: Path) -> list[Dependency]:
        """收集全部生态的依赖声明。"""
        all_deps: list[Dependency] = []
        parsers = [
            self._parse_python_deps,
            self._parse_npm_deps,
            self._parse_cargo_deps,
            self._parse_go_deps,
            self._parse_maven_deps,
            self._parse_gradle_deps,
            self._parse_gemfile_deps,
            self._parse_composer_deps,
            self._parse_nuget_deps,
        ]
        for parser in parsers:
            all_deps.extend(parser(project_root))
        return all_deps

    @staticmethod
    def _dedupe_dependencies(deps: list[Dependency]) -> list[Dependency]:
        """按 name+version+ecosystem 去重。"""
        seen: set[tuple[str, str, str]] = set()
        unique: list[Dependency] = []
        for dep in deps:
            key = (dep.name, dep.version, dep.ecosystem)
            if key not in seen:
                seen.add(key)
                unique.append(dep)
        return unique

    def generate_from_project(self, project_root: Path) -> SBOM:
        """自动检测项目语言并生成完整 SBOM"""
        sbom = SBOM()
        sbom.name = project_root.name

        sbom.packages = self._dedupe_dependencies(self._collect_all_dependencies(project_root))

        # 添加关系
        for i in range(len(sbom.packages)):
            sbom.relationships.append(
                {
                    "spdxElementId": f"SPDXRef-Package-{i}",
                    "relationshipType": "DEPENDS_ON",
                    "relatedSpdxElement": "SPDXRef-Package-ROOT",
                }
            )

        return sbom
