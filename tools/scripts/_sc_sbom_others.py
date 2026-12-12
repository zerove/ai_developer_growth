"""其他生态解析域混入：Maven/Gradle/Ruby Gemfile/PHP Composer/.NET NuGet 解析。

消费须从门面 ``tools.scripts._sc_sbom`` 导入组合类 SBOMGenerator；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from tools.scripts._sc_models import Dependency

logger = logging.getLogger(__name__)


class _SBOMOthersMixin:
    """其他生态解析域混入：Maven/Gradle/Ruby Gemfile/PHP Composer/.NET NuGet 解析。（混入，方法体逐字搬移）。"""

    def _parse_maven_deps(self, project_root: Path) -> list[Dependency]:
        """解析 Maven 依赖 (pom.xml).

        V2.20 P4-40 拆分: 抽 _extract_maven_dep 收口单 dep XML 解析,
        _parse_pom_xml 收口 XML 加载 + 遍历, 主函数仅文件存在 + try/except.
        """
        deps: list[Dependency] = []
        pom_xml = project_root / "pom.xml"
        if not pom_xml.exists():
            return deps
        try:
            deps = self._parse_pom_xml(pom_xml)
        except (OSError, ValueError, TypeError, AttributeError) as e:  # noqa: BLE001 -- 解析 pom.xml：XML 解析边界
            logger.warning(f"Failed to parse pom.xml: {e}")
        return deps

    def _parse_pom_xml(self, pom_xml: Path) -> list[Dependency]:
        """解析 pom.xml 文件, 提取所有 dependencies.

        Args:
            pom_xml: pom.xml 路径

        Returns:
            dependency 列表
        """
        import xml.etree.ElementTree as ET

        tree = ET.parse(pom_xml)  # nosec B320 - parsing local trusted pom.xml
        root = tree.getroot()
        ns = {"m": "http://maven.apache.org/POM/4.0.0"}

        deps: list[Dependency] = []
        for dep_elem in root.findall(".//m:dependency", ns):
            dep = self._extract_maven_dep(dep_elem, ns)
            if dep is not None:
                deps.append(dep)
        return deps

    def _extract_maven_dep(self, dep_elem: object, ns: dict[str, str]) -> Dependency | None:
        """从 XML dependency 元素提取 Dependency 对象.

        Args:
            dep_elem: XML dependency 元素
            ns: Maven 命名空间

        Returns:
            Dependency 对象 (None if groupId/artifactId 缺失)
        """
        group_id = dep_elem.find("m:groupId", ns)  # type: ignore[attr-defined]
        artifact_id = dep_elem.find("m:artifactId", ns)  # type: ignore[attr-defined]
        version_elem = dep_elem.find("m:version", ns)  # type: ignore[attr-defined]
        scope_elem = dep_elem.find("m:scope", ns)  # type: ignore[attr-defined]

        if group_id is None or artifact_id is None:
            return None

        version = version_elem.text if version_elem is not None else ""
        scope = scope_elem.text if scope_elem is not None else "compile"
        return Dependency(
            name=f"{group_id.text}:{artifact_id.text}",
            version=version or "",
            ecosystem="maven",
            is_direct=scope == "compile",
        )

    def _parse_gradle_deps(self, project_root: Path) -> list[Dependency]:
        """解析 Gradle 依赖 (build.gradle / build.gradle.kts)。"""
        deps: list[Dependency] = []
        for gradle_name in ("build.gradle", "build.gradle.kts"):
            gradle_file = project_root / gradle_name
            if not gradle_file.exists():
                continue
            try:
                content = gradle_file.read_text(encoding="utf-8", errors="ignore")
            except OSError as e:
                logger.warning(f"Failed to parse {gradle_name}: {e}")
                continue
            # 匹配 implementation/api/testImplementation 'group:artifact:version' 两种引号风格
            import re

            pattern = re.compile(
                r"""(?:implementation|api|compile|runtimeOnly|testImplementation)\s+['"]([^'":]+):([^'":]+):([^'"]+)['"]"""
            )
            for match in pattern.finditer(content):
                group, artifact, version = match.group(1), match.group(2), match.group(3)
                deps.append(
                    Dependency(
                        name=f"{group}:{artifact}",
                        version=version.strip(),
                        ecosystem="maven",
                        is_direct=True,
                    )
                )
        return deps

    def _parse_gemfile_deps(self, project_root: Path) -> list[Dependency]:
        """解析 Ruby 依赖 (Gemfile + Gemfile.lock)。"""
        deps: list[Dependency] = []
        gemfile = project_root / "Gemfile"
        if not gemfile.exists():
            return deps
        try:
            content = gemfile.read_text(encoding="utf-8", errors="ignore")
        except OSError as e:
            logger.warning(f"Failed to parse Gemfile: {e}")
            return deps
        import re

        # 匹配 gem "rails", "~> 7.0" 与 gem 'sinatra', '4.0'
        for match in re.compile(r"""^\s*gem\s+['"]([^'"]+)['"](?:\s*,\s*['"]([^'"]+)['"])?""", re.M).finditer(content):
            name = match.group(1)
            version = (match.group(2) or "").lstrip("~><= ")
            deps.append(Dependency(name=name, version=version, ecosystem="rubygems", is_direct=True))
        return deps

    def _parse_composer_deps(self, project_root: Path) -> list[Dependency]:
        """解析 PHP 依赖 (composer.json require 段)。"""
        composer_json = project_root / "composer.json"
        if not composer_json.exists():
            return []
        try:
            with open(composer_json, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            logger.warning(f"Failed to parse composer.json: {e}")
            return []
        deps = []
        for name, constraint in (data.get("require") or {}).items():
            if name == "php":
                continue
            version = constraint.lstrip("v^~>=< ")
            deps.append(Dependency(name=name, version=version, ecosystem="packagist", is_direct=True))
        return deps

    def _parse_nuget_deps(self, project_root: Path) -> list[Dependency]:
        """解析 .NET 依赖 (csproj 的 PackageReference)。"""
        deps: list[Dependency] = []
        csproj_files = list(project_root.rglob("*.csproj"))
        if not csproj_files:
            return deps
        import re

        for csproj in csproj_files[:20]:  # 防御超大仓库
            try:
                content = csproj.read_text(encoding="utf-8", errors="ignore")
            except OSError as e:
                logger.warning(f"Failed to parse {csproj.name}: {e}")
                continue
            for match in re.compile(r'<PackageReference\s+Include="([^"]+)"\s+Version="([^"]+)"').finditer(content):
                deps.append(
                    Dependency(
                        name=match.group(1),
                        version=match.group(2),
                        ecosystem="nuget",
                        is_direct=True,
                    )
                )
        return deps
