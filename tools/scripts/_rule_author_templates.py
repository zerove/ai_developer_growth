"""规则模板常量（ADR-140: 自 rule_author 逐字拆出）。"""

from __future__ import annotations

TEMPLATES = {
    "anti_patterns": {
        "description": "Code patterns that should be avoided",
        "fields": [
            "id",
            "name",
            "severity",
            "category",
            "pattern",
            "message",
            "fix_hint",
        ],
        "example": {
            "id": "py-bare-except",
            "name": "Bare except clause",
            "severity": "error",
            "category": "error_handling",
            "pattern": "except\\s*:",
            "message": "Avoid bare except: use specific exception types",
            "fix_hint": "Replace 'except:' with 'except SpecificException:'",
        },
    },
    "naming_conventions": {
        "description": "Naming rules for functions, classes, variables",
        "fields": ["id", "name", "severity", "pattern", "message", "applies_to"],
        "example": {
            "id": "py-function-name",
            "name": "Function naming convention",
            "severity": "warning",
            "pattern": "^def [a-z][a-z0-9_]*\\(",
            "message": "Functions should use snake_case",
            "applies_to": "function",
        },
    },
    "complexity": {
        "description": "Code complexity limits",
        "fields": ["id", "name", "severity", "metric", "max_value", "message"],
        "example": {
            "id": "py-function-length",
            "name": "Function too long",
            "severity": "warning",
            "metric": "function_length",
            "max_value": 50,
            "message": "Functions should be under 50 lines",
        },
    },
}


SEVERITY_LEVELS = ["error", "warning", "info"]
CATEGORY_TYPES = [
    "security",
    "error_handling",
    "type_safety",
    "code_quality",
    "naming",
    "performance",
    "style",
]
