"""Cargo/Go 生态解析域混入：Cargo.toml/Cargo.lock 与 go.mod 解析（含 TOML 加载）。

消费须从门面 ``tools.scripts._sc_sbom`` 导入组合类 SBOMGenerator；
直接导入本混入将缺其他域方法（ADR-104 登记项）。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from tools.scripts._sc_models import Dependency

logger = logging.getLogger(__name__)


class _SBOMCargoGoMixin:
    """Cargo/Go 生态解析域混入：Cargo.toml/Cargo.lock 与 go.mod 解析（含 TOML 加载）。（混入，方法体逐字搬移）。"""

    @staticmethod
    def _load_toml(path: Path) -> dict[str, Any]:
        """加载 TOML 文件; 失败返回空字典。"""
        import tomllib

        with open(path, "rb") as f:
            return tomllib.load(f)

    def _parse_cargo_toml(self, project_root: Path) -> list[Dependency]:
        """解析 Cargo.toml 的直接依赖声明.

        V2.20 P4-43 拆分: 抽 _extract_cargo_version 收口 spec 字符串/字典类型判断,
        主函数仅 3 类 dep 遍历 + Dependency 构造.
        """
        deps: list[Dependency] = []
        cargo_toml = project_root / "Cargo.toml"
        if not cargo_toml.exists():
            return deps
        try:
            data = self._load_toml(cargo_toml)
            for dep_type in ["dependencies", "dev-dependencies", "build-dependencies"]:
                for name, spec in data.get(dep_type, {}).items():
                    version = self._extract_cargo_version(spec)
                    deps.append(Dependency(name=name, version=version, ecosystem="cargo", is_direct=True))
        except (OSError, TypeError, AttributeError, ValueError) as e:  # noqa: BLE001 -- 解析 Cargo.toml：tomllib 解析边界
            logger.warning(f"Failed to parse Cargo.toml: {e}")
        return deps

    @staticmethod
    def _extract_cargo_version(spec: object) -> str:
        """从 Cargo.toml spec 提取版本字符串.

        Args:
            spec: TOML spec (str 直接为版本 / dict 含 version 键 / 其他空字符串)

        Returns:
            version 字符串
        """
        if isinstance(spec, str):
            return spec
        if isinstance(spec, dict):
            return spec.get("version", "")
        return ""

    def _parse_cargo_lock(self, project_root: Path) -> list[Dependency]:
        """解析 Cargo.lock 的全部传递依赖。"""
        deps: list[Dependency] = []
        cargo_lock = project_root / "Cargo.lock"
        if not cargo_lock.exists():
            return deps
        try:
            data = self._load_toml(cargo_lock)
            for pkg in data.get("package", []):
                deps.append(
                    Dependency(
                        name=pkg.get("name", ""),
                        version=pkg.get("version", ""),
                        ecosystem="cargo",
                        is_direct=False,  # Cargo.lock 包含所有传递依赖
                    )
                )
        except (OSError, TypeError, AttributeError, ValueError) as e:  # noqa: BLE001 -- 解析 Cargo.lock：tomllib 解析边界
            logger.warning(f"Failed to parse Cargo.lock: {e}")
        return deps

    def _parse_cargo_deps(self, project_root: Path) -> list[Dependency]:
        """解析 Cargo 依赖 (Cargo.toml + Cargo.lock)"""
        return self._parse_cargo_toml(project_root) + self._parse_cargo_lock(project_root)

    def _parse_go_deps(self, project_root: Path) -> list[Dependency]:
        """解析 Go 依赖 (go.mod + go.sum).

        V2.20 P4-39 拆分: 抽 _parse_go_require_line 收口单行解析,
        主函数仅 try/except 包裹 + state machine 遍历.
        """
        deps: list[Dependency] = []
        go_mod = project_root / "go.mod"
        if not go_mod.exists():
            return deps
        try:
            content = go_mod.read_text()
            in_require = False
            for line in content.splitlines():
                dep, in_require = self._parse_go_require_line(line.strip(), in_require)
                if dep is not None:
                    deps.append(dep)
        except (OSError, UnicodeDecodeError) as e:  # noqa: BLE001 -- 读取 go.mod 文本边界
            logger.warning(f"Failed to parse go.mod: {e}")
        return deps

    def _parse_go_require_line(self, line: str, in_require: bool) -> tuple[Dependency | None, bool]:
        """解析单行 go.mod (V2.22 P6-3 拆分: 抽 _handle_require_block_marker + _build_go_dependency, 方法级 helper).

        Args:
            line: 已 strip 的行
            in_require: 当前是否在 require () 块内

        Returns:
            (Dependency 或 None, 更新后的 in_require 状态)
        """
        new_in_require, is_block_marker = self._handle_require_block_marker(line, in_require)
        if is_block_marker:
            return None, new_in_require
        if not (in_require or line.startswith("require ")):
            return None, in_require
        return self._build_go_dependency(line, in_require)

    def _handle_require_block_marker(self, line: str, in_require: bool) -> tuple[bool, bool]:
        """处理 require ( ... ) 块起止标记 (方法级 helper, 内部修改 self 状态).

        Args:
            line: 已 strip 的行
            in_require: 当前是否在 require 块内

        Returns:
            (new_in_require, is_block_marker) 元组:
            - new_in_require: 更新后的状态
            - is_block_marker: True 表示 'require (' 或 ')' 块起止
        """
        if line.startswith("require ("):
            return True, True
        if in_require and line == ")":
            return False, True
        return in_require, False

    def _build_go_dependency(self, line: str, in_require: bool) -> tuple[Dependency | None, bool]:
        """从 go.mod 单行构造 Dependency (方法级 helper).

        Args:
            line: 已 strip 的行 (需以 'require ' 开头)
            in_require: 当前是否在 require 块内

        Returns:
            (Dependency 或 None, in_require 状态)
        """
        parts = line.replace("require ", "").split()
        if len(parts) < 2:
            return None, in_require
        return (
            Dependency(
                name=parts[0],
                version=parts[1],
                ecosystem="go",
                is_direct=True,
            ),
            in_require,
        )
