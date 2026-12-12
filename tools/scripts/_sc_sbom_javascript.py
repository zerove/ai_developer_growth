"""JavaScript 生态解析域混入：package.json 与 package-lock.json 解析。

消费须从门面 ``tools.scripts._sc_sbom`` 导入组合类 SBOMGenerator；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from tools.scripts._sc_models import Dependency

logger = logging.getLogger(__name__)


class _SBOMJavaScriptMixin:
    """JavaScript 生态解析域混入：package.json 与 package-lock.json 解析。（混入，方法体逐字搬移）。"""

    @staticmethod
    def _parse_package_json(project_root: Path) -> list[Dependency]:
        """解析 package.json 的直接依赖。"""
        deps: list[Dependency] = []
        package_json = project_root / "package.json"
        if not package_json.exists():
            return deps
        try:
            with open(package_json) as f:
                data = json.load(f)
            for dep_type in ["dependencies", "devDependencies", "peerDependencies", "optionalDependencies"]:
                for name, version in data.get(dep_type, {}).items():
                    deps.append(Dependency(name=name, version=version.lstrip("^~>="), ecosystem="npm", is_direct=True))
        except (OSError, json.JSONDecodeError, TypeError, AttributeError, ValueError) as e:  # noqa: BLE001 -- 解析 package.json：json 解析边界
            logger.warning(f"Failed to parse package.json: {e}")
        return deps

    @staticmethod
    def _parse_package_lock(project_root: Path) -> list[Dependency]:
        """解析 package-lock.json 获取准确版本和传递依赖 (v2 packages 格式)。"""
        deps: list[Dependency] = []
        lock_file = project_root / "package-lock.json"
        if not lock_file.exists():
            return deps
        try:
            with open(lock_file) as f:
                data = json.load(f)
            for path, info in data.get("packages", {}).items():
                if path == "":
                    continue
                name = path.split("node_modules/")[-1]
                deps.append(
                    Dependency(
                        name=name,
                        version=info.get("version", ""),
                        ecosystem="npm",
                        is_direct=not info.get("dev", False),
                    )
                )
        except (OSError, json.JSONDecodeError, TypeError, AttributeError, ValueError) as e:  # noqa: BLE001 -- 解析 package-lock.json：json 解析边界
            logger.warning(f"Failed to parse package-lock.json: {e}")
        return deps

    def _parse_npm_deps(self, project_root: Path) -> list[Dependency]:
        """解析 npm 依赖 (package.json + package-lock.json)"""
        return self._parse_package_json(project_root) + self._parse_package_lock(project_root)
