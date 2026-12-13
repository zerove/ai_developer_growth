#!/usr/bin/env python3
"""
Case Study Validation Script

Validates case study submissions for quality and completeness.
Used in CI/CD and local pre-submission checks.

Usage:
    python validate_case_study.py --path case-studies/my-case/
    python validate_case_study.py --path case-studies/my-case/ --strict
    python validate_case_study.py --all  # Validate all cases

拆分说明：CaseStudyValidator 按域混入各 _validate_case_study_* 子模块
（结构 _structure / 效率 _efficiency / 内容 _content / 格式 _format /
状态与报告 _base），组合类在此定义以保 __module__ 与原导出面。
直接导入子模块混入将缺其他域方法，消费须从本门面导入。
"""

import argparse
import sys
from pathlib import Path

try:  # python -m tools.scripts.validate_case_study (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/validate_case_study.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._case_study_common import (  # noqa: E402
    extract_insights_section as extract_insights_section,
)
from tools.scripts._case_study_common import (
    extract_numbered_insights as extract_numbered_insights,
)
from tools.scripts._case_study_common import (
    extract_table_rows as extract_table_rows,
)
from tools.scripts._case_study_common import (
    has_efficiency_table as has_efficiency_table,
)
from tools.scripts._case_study_common import (
    parse_efficiency_values as parse_efficiency_values,
)
from tools.scripts._case_study_results import (  # noqa: E402
    Severity as Severity,
)
from tools.scripts._case_study_results import (
    ValidationResult as ValidationResult,
)
from tools.scripts._case_study_results import (
    _discover_case_studies as _discover_case_studies,
)
from tools.scripts._case_study_results import (
    print_results as print_results,
)
from tools.scripts._paths import resolve_repo_path as resolve_repo_path  # noqa: E402
from tools.scripts._validate_case_study_content import _ValidatorContentMixin  # noqa: E402
from tools.scripts._validate_case_study_efficiency import _ValidatorEfficiencyMixin  # noqa: E402
from tools.scripts._validate_case_study_format import _ValidatorFormatMixin  # noqa: E402
from tools.scripts._validate_case_study_scan import (  # noqa: E402
    _adg_scan as _adg_scan,
)
from tools.scripts._validate_case_study_scan import (
    _auth_check as _auth_check,
)
from tools.scripts._validate_case_study_scan import (
    _validate_all_cases as _validate_all_cases,
)
from tools.scripts._validate_case_study_scan import (
    _validate_single_case as _validate_single_case,
)
from tools.scripts._validate_case_study_structure import _ValidatorStructureMixin  # noqa: E402

__all__ = [
    "CaseStudyValidator",
    "Severity",
    "ValidationResult",
    "main",
    "print_results",
    "resolve_repo_path",
    "_adg_scan",
    "_auth_check",
    "_discover_case_studies",
    "_validate_all_cases",
    "_validate_single_case",
    "extract_insights_section",
    "extract_numbered_insights",
    "extract_table_rows",
    "has_efficiency_table",
    "parse_efficiency_values",
]


class CaseStudyValidator(
    _ValidatorStructureMixin,
    _ValidatorEfficiencyMixin,
    _ValidatorContentMixin,
    _ValidatorFormatMixin,
):
    """Validates case study structure and content quality."""


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate case study submissions")
    parser.add_argument("--path", type=str, help="Path to single case study directory")
    parser.add_argument("--all", action="store_true", help="Validate all cases in docs/case-studies/")
    parser.add_argument("--base", type=str, help="Base directory for --all (default: <repo>/docs/case-studies)")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--json", action="store_true", help="Output JSON format")
    parser.add_argument("--adg-scan", type=str, help="Scan code snippets in changed files")
    parser.add_argument("--auth-check", type=str, help="Check authenticity markers in changed files")
    args = parser.parse_args()

    base = resolve_repo_path(args.base) if args.base else resolve_repo_path("docs/case-studies")

    if args.adg_scan:
        return _adg_scan(args.adg_scan)
    elif args.auth_check:
        return _auth_check(args.auth_check)
    elif args.all:
        if not base.is_dir():
            print(f"No case studies directory found at {base}/")
            return 1
        case_items = _discover_case_studies(base)
        if not case_items:
            print(f"No case studies found in {base}/")
            return 1

        all_passed = _validate_all_cases(case_items, args.strict)
        return 0 if all_passed else 1

    elif args.path:
        case_path = Path(args.path)
        return _validate_single_case(case_path, args.strict, args.json)

    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
