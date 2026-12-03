"""Core data constants for ``tools.scripts.adg_cli.core`` (ADR-088 split)."""

from __future__ import annotations

from typing import Any

FIX_RULES: dict[str, dict[str, Any]] = {
    # Python fixes
    "py-bare-except": {
        "pattern": r"except\s*:",
        "replacement": "except Exception:",
        "language": "python",
    },
    "py-print-statement": {
        "pattern": r"\bprint\(",
        "replacement": None,
        "language": "python",
    },
    # JavaScript/TypeScript fixes
    "js-==null": {
        "pattern": r"==\s*null",
        "replacement": "=== null",
        "language": "javascript",
    },
    "js-==undefined": {
        "pattern": r"==\s*undefined",
        "replacement": "=== undefined",
        "language": "javascript",
    },
    "js-!=null": {
        "pattern": r"!=\s*null",
        "replacement": "!== null",
        "language": "javascript",
    },
    "js-!=undefined": {
        "pattern": r"!=\s*undefined",
        "replacement": "!== undefined",
        "language": "javascript",
    },
    "js-eval": {
        "pattern": r"\beval\(",
        "replacement": None,
        "language": "javascript",
    },
    # Rust fixes
    "rust-unwrap": {
        "pattern": r"\.unwrap\(\)",
        "replacement": None,
        "language": "rust",
    },
    # Common fixes
    "common-eval-exec": {
        "pattern": r"\b(eval|exec)\(",
        "replacement": None,
        "language": "common",
    },
    "common-hardcoded-secret": {
        "pattern": r'(SECRET|PASSWORD|API_KEY|TOKEN)\s*=\s*["\'][^"\']+["\']',
        "replacement": None,
        "language": "common",
    },
    # Go fixes
    "go-println": {
        "pattern": r"\bfmt\.Println\(",
        "replacement": "log.Println(",
        "language": "go",
    },
    "go-err-nil": {
        "pattern": r"if err != nil \{\s*return err\s*\}",
        "replacement": None,
        "language": "go",
    },
    # TypeScript fixes
    "ts-any": {
        "pattern": r":\s*any\b",
        "replacement": None,
        "language": "typescript",
    },
    "ts-ignore": {
        "pattern": r"//\s*@ts-ignore",
        "replacement": None,
        "language": "typescript",
    },
    # Rust extended
    "rust-unwrap-question": {
        "pattern": r"\.unwrap\(\)",
        "replacement": ".unwrap_or_default()",
        "language": "rust",
    },
    "rust-panic-macro": {
        "pattern": r"\bpanic!\(",
        "replacement": "return Err(",
        "language": "rust",
    },
    # Python extended
    "py-global": {
        "pattern": r"\bglobal\s+\w+",
        "replacement": None,
        "language": "python",
    },
    "py-mutable-default": {
        "pattern": r"def\s+\w+\(.*?=\s*(\[\]|\{\})\)",
        "replacement": None,
        "language": "python",
    },
}

_DEFAULT_PRE_PUSH_HOOK = """#!/bin/bash
# ADG Governance Pre-push Hook
# Installed by: adg install-hooks --pre-push

set -euo pipefail

REMOTE="$1"
URL="$2"

echo "🔍 ADG Pre-push Governance Check..."

# Try system adg first
if command -v adg &> /dev/null; then
    adg check . --severity error
elif [ -x "$HOME/.local/bin/adg" ]; then
    $HOME/.local/bin/adg check . --severity error
else
    echo "⚠️  adg not found. Skipping."
    exit 0
fi

EXIT_CODE=$?

if [ $EXIT_CODE -ne 0 ]; then
    echo ""
    echo "❌ Pre-push check failed. Fix errors before pushing."
    echo "   Run: adg check ."
    echo "   Report: adg report ."
    echo "   Skip: git push --no-verify"
    exit 1
fi

echo "✅ Pre-push check passed."
"""

_DEFAULT_PRE_COMMIT_HOOK = """#!/bin/bash
# ADG Governance Pre-commit Hook
# Installed by: adg install-hooks

STAGED_FILES=$(git diff --cached --name-only --diff-filter=ACM)

CODE_FILES=$(echo "$STAGED_FILES" | grep -E '\\.(py|rs|ts|js|go|java|kt|rb|php|swift|dart|scala)$' || true)

if [ -z "$CODE_FILES" ]; then
    exit 0
fi

echo "🔍 ADG Governance Check on staged files..."

ISSUES=0
ERRORS=0

for FILE in $CODE_FILES; do
    if [ ! -f "$FILE" ]; then
        continue
    fi

    if command -v adg &> /dev/null; then
        OUTPUT=$(adg check "$FILE" 2>&1) || true
    elif [ -x "$HOME/.local/bin/adg" ]; then
        OUTPUT=$($HOME/.local/bin/adg check "$FILE" 2>&1) || true
    else
        echo "⚠️  adg not found. Skipping check."
        exit 0
    fi

    FILE_ERRORS=$(echo "$OUTPUT" | grep -c "error" || true)
    FILE_ISSUES=$(echo "$OUTPUT" | grep -c "warning" || true)

    if [ "$FILE_ERRORS" -gt 0 ]; then
        echo "❌ $FILE: $FILE_ERRORS errors"
        echo "$OUTPUT" | grep "error" | head -5
        ERRORS=$((ERRORS + FILE_ERRORS))
    fi

    if [ "$FILE_ISSUES" -gt 0 ]; then
        echo "⚠️  $FILE: $FILE_ISSUES warnings"
        ISSUES=$((ISSUES + FILE_ISSUES))
    fi
done

if [ $ERRORS -gt 0 ]; then
    echo ""
    echo "❌ Governance check failed with $ERRORS errors."
    echo "   Fix errors before committing."
    echo "   Skip: git commit --no-verify"
    exit 1
fi

if [ $ISSUES -gt 0 ]; then
    echo ""
    echo "⚠️  Found $ISSUES warnings (non-blocking)."
fi

echo "✅ Governance check passed."
"""
