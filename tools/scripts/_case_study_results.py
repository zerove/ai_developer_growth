"""Case study 验证结果输出与发现辅助。"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Severity(Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass
class ValidationResult:
    severity: Severity
    message: str
    file: str = ""
    line: int = 0


def _partition_by_severity(results: list[ValidationResult]) -> tuple[list[ValidationResult], list[ValidationResult]]:
    """按严重度二分: errors / warnings。"""
    errors = [r for r in results if r.severity == Severity.ERROR]
    warnings = [r for r in results if r.severity == Severity.WARNING]
    return errors, warnings


def _print_severity_section(icon: str, label: str, items: list[ValidationResult]) -> None:
    """打印单个严重度段。"""
    if not items:
        return
    print(f"\n  {icon} {len(items)} {label}:")
    for item in items:
        loc = f" ({item.file}:{item.line})" if item.file else ""
        print(f"  {loc}  {item.message}")


def _discover_case_studies(base: Path) -> list[Path]:
    """Discover case study items in the base directory."""
    return sorted([d for d in base.iterdir() if not d.name.startswith(".") and (d.is_dir() or d.suffix == ".md")])
