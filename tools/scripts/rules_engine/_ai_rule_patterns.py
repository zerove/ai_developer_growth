"""AI 规则生成的内置 pattern detector。"""

from __future__ import annotations

from typing import Any

# Patterns that indicate potential rule candidates
PATTERN_DETECTORS: list[dict[str, Any]] = [
    {
        "id": "detected-eval-usage",
        "pattern": r"\beval\s*\(|\bexec\s*\(",
        "name": "Dynamic code execution",
        "severity": "error",
        "category": "security",
        "message": "eval/exec detected in codebase - security risk",
        "fix_hint": "Replace with safer alternatives",
    },
    {
        "id": "detected-print-logging",
        "pattern": r"\bprint\s*\(|\bprintln\s*\(",
        "name": "Print statements",
        "severity": "warning",
        "category": "code_quality",
        "message": "Print statements should use proper logging",
        "fix_hint": "Replace with logging module",
    },
    {
        "id": "detected-todo-fixme",
        "pattern": r"TODO|FIXME|HACK|XXX",
        "name": "Unresolved TODO/FIXME",
        "severity": "info",
        "category": "code_quality",
        "message": "Unresolved TODO/FIXME comments found",
        "fix_hint": "Address or create tickets for these items",
    },
    {
        "id": "detected-hardcoded-string",
        "pattern": r'(?:(?:url|endpoint|host|address)\s*=\s*["\']https?://)',
        "name": "Hardcoded URL",
        "severity": "warning",
        "category": "config",
        "message": "Hardcoded URLs should use configuration",
        "fix_hint": "Move to environment variables or config files",
    },
    {
        "id": "detected-empty-catch",
        "pattern": r"catch\s*(?:\([^)]*\))?\s*\{\s*\}|except.*:\s*pass\s*$",
        "name": "Empty catch/except block",
        "severity": "error",
        "category": "error_handling",
        "message": "Empty exception handlers hide bugs",
        "fix_hint": "Log the exception or re-raise",
    },
    {
        "id": "detected-bare-except",
        "pattern": r"except\s*:",
        "name": "Bare except clause",
        "severity": "error",
        "category": "error_handling",
        "message": "Bare except catches all exceptions including SystemExit",
        "fix_hint": "Catch specific exceptions",
    },
    {
        "id": "detected-magic-numbers",
        "pattern": r"(?:if|while|for)\s*\(?\s*\w+\s*[><=!]+\s*(?:0x[0-9a-fA-F]+|\d{3,})\b",
        "name": "Magic numbers",
        "severity": "info",
        "category": "code_quality",
        "message": "Magic numbers should be named constants",
        "fix_hint": "Extract to named constants",
    },
    {
        "id": "detected-deep-nesting",
        "pattern": r"    (?:if|for|while|try).*\n(?:        (?:if|for|while|try).*\n){2,}",
        "name": "Deep nesting",
        "severity": "warning",
        "category": "code_quality",
        "message": "Deeply nested code reduces readability",
        "fix_hint": "Extract into helper functions or use early returns",
    },
    {
        "id": "detected-console-log",
        "pattern": r"console\.(?:log|debug|warn|error)\s*\(",
        "name": "Console.log usage",
        "severity": "info",
        "category": "code_quality",
        "message": "Console.log should not be in production code",
        "fix_hint": "Use a proper logging library",
    },
    {
        "id": "detected-sql-string",
        "pattern": r'(?:execute|query)\s*\(.*(?:f["\']|\.format\(|%\s)',
        "name": "SQL injection risk",
        "severity": "error",
        "category": "security",
        "message": "String formatting in SQL enables injection",
        "fix_hint": "Use parameterized queries",
    },
]
