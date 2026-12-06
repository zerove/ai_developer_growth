"""Validator CLI 输出辅助。"""

from __future__ import annotations

import json

from .models import ValidationResult

SEVERITY_ICONS = {"error": "error", "warning": "warning", "info": "info"}


def _print_json_results(results: list[ValidationResult]) -> int:
    """Print validation results in JSON format. Returns exit code."""
    output = {
        "results": [r.to_dict() for r in results],
        "total_files": len(results),
        "total_errors": sum(r.error_count for r in results),
        "total_warnings": sum(r.warning_count for r in results),
        "total_info": sum(r.info_count for r in results),
        "passed": all(r.passed for r in results),
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0 if output["passed"] else 1


def _print_text_results(results: list[ValidationResult]) -> int:
    """Print validation results in text format. Returns exit code."""
    total_errors = 0
    total_warnings = 0

    for result in results:
        if not result.issues:
            continue

        print(f"\n  {result.file} ({result.language}, {result.lines_checked} lines)")

        for issue in sorted(result.issues, key=lambda x: (x.severity, x.line)):
            icon = SEVERITY_ICONS.get(issue.severity, "?")
            loc = f":{issue.line}" if issue.line > 0 else ""
            print(f"    {icon} [{issue.rule_id}] {issue.message}{loc}")
            if issue.fix_hint:
                print(f"      -> {issue.fix_hint}")

            if issue.severity == "error":
                total_errors += 1
            elif issue.severity == "warning":
                total_warnings += 1

    print("\n  Summary:")
    print(f"    Files checked: {len(results)}")
    print(f"    Errors:   {total_errors}")
    print(f"    Warnings: {total_warnings}")

    if total_errors > 0:
        print("\n  FAILED - errors must be fixed")
        return 1
    elif total_warnings > 0:
        print("\n  PASSED with warnings")
        return 0
    else:
        print("\n  PASSED - all checks clean")
        return 0
