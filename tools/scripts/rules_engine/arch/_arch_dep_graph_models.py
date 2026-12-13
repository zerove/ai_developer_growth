"""arch dependency_graph 模型与常量真源（ADR-136），由门面 dependency_graph 再导出。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..models import Issue
from ._dependency_graph_helpers import CycleExemption as CycleExemption
from ._dependency_graph_helpers import _parse_cycle_exemptions as _parse_cycle_exemptions


@dataclass
class DependencyIssue:
    """A single architecture-level issue."""

    severity: str  # error, warning, info
    category: str  # "cycle", "layer-violation", "hub"
    file: str
    line: int
    message: str
    related_files: list[str] = field(default_factory=list)

    def to_issue(self, rule_id: str) -> Issue:
        return Issue(
            rule_id=rule_id,
            severity=self.severity,
            category=f"architecture.{self.category}",
            file=self.file,
            line=self.line,
            message=self.message,
        )


IMPORT_PATTERNS: dict[str, list[str]] = {
    "typescript": [
        r"import\s+.*\s+from\s+['\"](\.[^'\"]+)['\"]",
        r"import\s+['\"](\.[^'\"]+)['\"]",
    ],
    "javascript": [
        r"require\s*\(\s*['\"](\.[^'\"]+)['\"]",
        r"import\s+.*\s+from\s+['\"](\.[^'\"]+)['\"]",
    ],
    "java": [
        r"import\s+(\w+(?:\.\w+)+);",
    ],
    "go": [
        r'import\s+"([^"]+)"',
    ],
    "rust": [
        r"use\s+(\w+(?:::\w+)*)",
        r"extern\s+crate\s+(\w+)",
    ],
}

ANALYZED_LANGUAGES = {"python", "typescript", "javascript", "java", "go", "rust"}

LANGUAGE_EXTS: dict[str, list[str]] = {
    "python": [".py"],
    "typescript": [".ts", ".tsx"],
    "javascript": [".js", ".jsx", ".mjs"],
    "java": [".java"],
    "go": [".go"],
    "rust": [".rs"],
}


@dataclass
class ArchitectureSettings:
    """``.adg/architecture.yml`` 中与依赖图相关的设置。

    该文件此前只有 ``layers`` 被解析, ``cycle_detection`` / ``hub_detection``
    段落是**摆设**（写了不生效）。现由本类统一承载, 让配置真正生效。
    """

    cycle_detection_enabled: bool = True
    max_cycle_length: int = 10
    cycle_exemptions: list[CycleExemption] = field(default_factory=list)
    hub_detection_enabled: bool = True
    hub_threshold: int = 25
    hub_exclude_patterns: list[str] = field(default_factory=list)

    @classmethod
    def from_yaml(cls, path: Path) -> ArchitectureSettings:
        """从 YAML 读取设置；文件缺失/解析失败时返回默认值（不 fail-open 到"无检查"）。"""
        settings = cls()
        try:
            import yaml

            if not path.exists():
                return settings
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                return settings
        except Exception:  # noqa: BLE001 - 配置坏了也要继续检查, 只是用默认值
            return settings

        cycle = data.get("cycle_detection") or {}
        if isinstance(cycle, dict):
            settings.cycle_detection_enabled = bool(cycle.get("enabled", True))
            settings.max_cycle_length = int(cycle.get("max_cycle_length", 10) or 10)
            settings.cycle_exemptions = _parse_cycle_exemptions(cycle.get("exemptions"))

        hub = data.get("hub_detection") or {}
        if isinstance(hub, dict):
            settings.hub_detection_enabled = bool(hub.get("enabled", True))
            settings.hub_threshold = int(hub.get("threshold", 25) or 25)
            excludes = hub.get("exclude_patterns")
            settings.hub_exclude_patterns = [str(p) for p in excludes] if isinstance(excludes, list) else []
        return settings
