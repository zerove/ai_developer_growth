"""Output helpers for ``cmd_fix`` (ADR-088 split)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _print_fix_header(target: Path, language: str | None) -> None:
    """Print the fix command header."""
    print(f"\n\033[1m\033[36m{'=' * 60}\033[0m")
    print("\033[1m\033[36m  ADG 🔧 Auto-fix\033[0m")
    print(f"\033[1m\033[36m{'=' * 60}\033[0m\n")

    print(f"\033[1mTarget:\033[0m {target}")
    if language:
        print(f"\033[1mLanguage:\033[0m {language}")
    print()


def _print_fix_results(stats: dict[str, Any]) -> None:
    """Print fix results."""
    print("\033[1mResults:\033[0m")
    print(f"  Files modified: {stats['files']}")
    print(f"  Rules applied:  {stats['fixed']}")
    print(f"  Rules skipped:  {stats['skipped']}")
    print(f"  Errors:         {stats['errors']}")
    print()

    if stats["fixed"] > 0:
        print("\033[32m\033[1m✅ Fixes applied successfully\033[0m")
    elif stats["errors"] > 0:
        print("\033[31m\033[1m❌ Some errors occurred\033[0m")
    else:
        print("\033[33m\033[1m⚠️  No automatic fixes available\033[0m")
        print("   Some issues require manual fixes.")


def _render_smart_stats(stats: dict[str, object]) -> str:
    lines = [
        f"Smart fix (AutoFixOrchestrator): scanned {stats['files_scanned']} files",
        f"  fixes applied: {stats['fixes_applied']}",
        f"  errors: {stats['errors']}",
    ]
    return "\n".join(lines)
