"""AI hallucination pattern detector for code review.

Detects common patterns in AI-generated code that may indicate
hallucinated implementations, incorrect API usage, or unsafe patterns.

Usage:
    from tools.scripts.rules_engine.hallucination_detector import detect_hallucinations

    results = detect_hallucinations(Path("src/"))
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._hallucination_patterns import _ALL_PATTERNS as _ALL_PATTERNS
from ._hallucination_patterns import _HALLUCINATED_APIS as _HALLUCINATED_APIS
from ._hallucination_patterns import _IGNORE_DIRS as _IGNORE_DIRS
from ._hallucination_patterns import _IGNORE_FILES as _IGNORE_FILES
from ._hallucination_patterns import _LOGIC_HALLUCINATIONS as _LOGIC_HALLUCINATIONS
from ._hallucination_patterns import _UNSAFE_PATTERNS as _UNSAFE_PATTERNS


@dataclass
class HallucinationFinding:
    """A single hallucination risk finding."""

    file: str
    line: int
    column: int
    pattern_id: str
    severity: str  # "high", "medium", "low"
    category: str  # "api-misuse", "hallucinated-api", "unsafe-pattern", "logic-error"
    message: str
    evidence: str
    confidence: float  # 0.0-1.0


@dataclass
class HallucinationReport:
    """Report of hallucination analysis for a file or directory."""

    findings: list[HallucinationFinding] = field(default_factory=list)
    files_scanned: int = 0
    total_findings: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0

    def __post_init__(self) -> None:
        self._recount()

    def _recount(self) -> None:
        """Recompute aggregate counts from findings list."""
        self.total_findings = len(self.findings)
        self.high_count = sum(1 for f in self.findings if f.severity == "high")
        self.medium_count = sum(1 for f in self.findings if f.severity == "medium")
        self.low_count = sum(1 for f in self.findings if f.severity == "low")


# ─────────────────────────────────────────────────────────────
# Pattern definitions
# ─────────────────────────────────────────────────────────────


def _should_ignore_file(filepath: Path) -> bool:
    """Check if file should be ignored in hallucination scanning."""
    # Check by filename
    if filepath.name in _IGNORE_FILES:
        return True
    # Check by directory path
    parts = filepath.parts
    return any(part in _IGNORE_DIRS for part in parts)


def _is_in_string(line: str, pos: int) -> bool:
    """Check if position is inside a string literal."""
    in_str = False
    str_char = None
    i = 0
    while i < pos and i < len(line):
        ch = line[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == str_char:
                in_str = False
                str_char = None
        else:
            if ch in ('"', "'"):
                in_str = True
                str_char = ch
        i += 1
    return in_str


def _is_comment(line: str, pos: int) -> bool:
    """Check if position is inside a comment."""
    stripped = line.lstrip()
    if stripped.startswith("#"):
        return True
    # Check for // style comments (JS/TS/Java/C)
    for i, ch in enumerate(line):
        if i >= pos:
            break
        if ch in ('"', "'"):
            # Skip string contents
            end = line.find(ch, i + 1)
            if end != -1:
                i = end + 1
                continue
        if ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
            return pos > i
    return False


def _create_finding(
    filepath: Path,
    line_num: int,
    pos: int,
    pattern_def: dict[str, Any],
    line: str,
) -> HallucinationFinding:
    """Create a hallucination finding."""
    return HallucinationFinding(
        file=str(filepath),
        line=line_num,
        column=pos,
        pattern_id=str(pattern_def["id"]),
        severity=str(pattern_def["severity"]),
        category=str(pattern_def["category"]),
        message=str(pattern_def["message"]),
        evidence=line.strip(),
        confidence=float(pattern_def["confidence"]),
    )


def _scan_line_for_patterns(
    line: str,
    line_num: int,
    filepath: Path,
    report: HallucinationReport,
) -> None:
    """Scan a single line for hallucination patterns."""
    for pattern_def in _ALL_PATTERNS:
        regex = pattern_def["pattern"]
        assert isinstance(regex, str)
        match = re.search(regex, line)
        if match:
            pos = match.start()
            if _is_in_string(line, pos):
                continue
            if _is_comment(line, pos):
                continue

            finding = _create_finding(filepath, line_num, pos, pattern_def, line)
            report.findings.append(finding)


def detect_hallucinations_in_file(filepath: Path) -> HallucinationReport:
    """Scan a single file for hallucination patterns.

    Args:
        filepath: Path to the file to scan.

    Returns:
        HallucinationReport with all findings.
    """
    if _should_ignore_file(filepath):
        return HallucinationReport(files_scanned=1, findings=[])

    report = HallucinationReport(files_scanned=0, findings=[])

    try:
        content = filepath.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return report

    report.files_scanned = 1
    lines = content.splitlines()

    for line_num, line in enumerate(lines, 1):
        _scan_line_for_patterns(line, line_num, filepath, report)

    report._recount()
    return report


def detect_hallucinations(dirpath: Path, languages: list[str] | None = None) -> HallucinationReport:
    """Scan a directory for hallucination patterns (V2.21 P5-47 拆分: 抽 _collect_target_files + _merge_reports).

    Args:
        dirpath: Directory to scan.
        languages: Filter to these languages (None = all).

    Returns:
        Combined HallucinationReport for all files.
    """
    combined = HallucinationReport(files_scanned=0, findings=[])

    for filepath in _collect_target_files(dirpath):
        report = detect_hallucinations_in_file(filepath)
        combined.findings.extend(report.findings)
        combined.files_scanned += report.files_scanned

    _merge_reports(combined)
    return combined


def _collect_target_files(dirpath: Path) -> list[Path]:
    """收集待扫描文件 (按扩展名, 跳过 ignore 目录, 上限 5000, 模块级 helper).

    Args:
        dirpath: 扫描根目录

    Returns:
        文件路径列表
    """
    exts = {
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".rs",
        ".go",
        ".java",
        ".cs",
        ".rb",
        ".php",
    }
    ignore_dirs = {
        "node_modules",
        ".git",
        "__pycache__",
        ".venv",
        "venv",
        "dist",
        "build",
        ".cache",
    }

    files: list[Path] = []
    for ext in exts:
        files.extend(dirpath.rglob(f"*{ext}"))
    files = [f for f in files if not any(d in f.parts for d in ignore_dirs)]
    return sorted(files)[:5000]  # Cap


def _merge_reports(combined: HallucinationReport) -> None:
    """汇总报告计数 (high/medium/low/total, 模块级 helper, 内部修改 combined).

    Args:
        combined: 合并目标报告
    """
    combined.total_findings = len(combined.findings)
    combined.high_count = sum(1 for f in combined.findings if f.severity == "high")
    combined.medium_count = sum(1 for f in combined.findings if f.severity == "medium")
    combined.low_count = sum(1 for f in combined.findings if f.severity == "low")


def format_hallucination_report(report: HallucinationReport) -> str:
    """Format a hallucination report as human-readable text."""
    lines = [
        "AI Hallucination Pattern Analysis",
        "=" * 60,
        f"Files scanned: {report.files_scanned}",
        f"Total findings: {report.total_findings}",
        f"  High:   {report.high_count}",
        f"  Medium: {report.medium_count}",
        f"  Low:    {report.low_count}",
        "",
    ]

    if not report.findings:
        lines.append("✅ No hallucination patterns detected.")
        return "\n".join(lines)

    # Group by severity
    for severity in ("high", "medium", "low"):
        findings = [f for f in report.findings if f.severity == severity]
        if not findings:
            continue

        icon = {"high": "🔴", "medium": "🟡", "low": "🔵"}[severity]
        lines.append(f"\n{icon} {severity.upper()} SEVERITY ({len(findings)} findings)")
        lines.append("-" * 40)

        for finding in findings:
            lines.append(f"  {finding.file}:{finding.line} [{finding.pattern_id}]")
            lines.append(f"    {finding.message}")
            lines.append(f"    Evidence: {finding.evidence}")
            lines.append(f"    Confidence: {finding.confidence:.0%}")
            lines.append("")

    return "\n".join(lines)
