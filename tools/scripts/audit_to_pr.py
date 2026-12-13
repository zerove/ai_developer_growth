#!/usr/bin/env python3
"""治理审计到 PR 报告生成器（门面，ADR-138）。

用法见 _audit_to_pr_main / _audit_to_pr_core / _audit_to_pr_pr 子模块真源。
"""

from __future__ import annotations

import argparse as argparse
import json as json
import os as os
import subprocess as subprocess
import sys
from contextlib import suppress as suppress
from datetime import datetime as datetime
from pathlib import Path as Path
from typing import Any as Any

from tools.scripts._audit_to_pr_cli import _build_audit_cmd as _build_audit_cmd
from tools.scripts._audit_to_pr_cli import _build_audit_to_pr_parser as _build_audit_to_pr_parser
from tools.scripts._audit_to_pr_core import _AUDIT_SEPARATOR as _AUDIT_SEPARATOR
from tools.scripts._audit_to_pr_core import _process_audit_line as _process_audit_line
from tools.scripts._audit_to_pr_core import format_audit_results as format_audit_results
from tools.scripts._audit_to_pr_core import format_audit_results_json as format_audit_results_json
from tools.scripts._audit_to_pr_core import format_pr_report as format_pr_report
from tools.scripts._audit_to_pr_core import parse_audit_output as parse_audit_output
from tools.scripts._audit_to_pr_core import run_governance_audit as run_governance_audit
from tools.scripts._audit_to_pr_counts import _count_violations_by_severity as _count_violations_by_severity
from tools.scripts._audit_to_pr_counts import _severity_icon as _severity_icon
from tools.scripts._audit_to_pr_format import _build_failed_checks_section as _build_failed_checks_section
from tools.scripts._audit_to_pr_format import _build_footer as _build_footer
from tools.scripts._audit_to_pr_format import _build_passed_checks_section as _build_passed_checks_section
from tools.scripts._audit_to_pr_format import _build_raw_output_section as _build_raw_output_section
from tools.scripts._audit_to_pr_format import _build_report_footer as _build_report_footer
from tools.scripts._audit_to_pr_format import _build_report_header as _build_report_header
from tools.scripts._audit_to_pr_format import _build_summary_lines as _build_summary_lines
from tools.scripts._audit_to_pr_format import _build_violations_table as _build_violations_table
from tools.scripts._audit_to_pr_format import _format_audit_error as _format_audit_error
from tools.scripts._audit_to_pr_format import _format_audit_result as _format_audit_result
from tools.scripts._audit_to_pr_main import _handle_create_pr as _handle_create_pr
from tools.scripts._audit_to_pr_main import _handle_output as _handle_output
from tools.scripts._audit_to_pr_main import _handle_stdin_mode as _handle_stdin_mode
from tools.scripts._audit_to_pr_main import _handle_stdout_output as _handle_stdout_output
from tools.scripts._audit_to_pr_main import _run_audit_and_generate_report as _run_audit_and_generate_report
from tools.scripts._audit_to_pr_main import _run_audit_workflow as _run_audit_workflow
from tools.scripts._audit_to_pr_main import main as main
from tools.scripts._audit_to_pr_parse import _parse_check_line as _parse_check_line
from tools.scripts._audit_to_pr_parse import _parse_failed_summary_line as _parse_failed_summary_line
from tools.scripts._audit_to_pr_pr import _check_gh_cli as _check_gh_cli
from tools.scripts._audit_to_pr_pr import _check_git_repo as _check_git_repo
from tools.scripts._audit_to_pr_pr import _create_pr_with_body as _create_pr_with_body
from tools.scripts._audit_to_pr_pr import _create_temp_branch as _create_temp_branch
from tools.scripts._audit_to_pr_pr import _get_current_branch as _get_current_branch
from tools.scripts._audit_to_pr_pr import _push_branch as _push_branch
from tools.scripts._audit_to_pr_pr import _resolve_head_branch as _resolve_head_branch
from tools.scripts._audit_to_pr_pr import _write_body_to_tempfile as _write_body_to_tempfile
from tools.scripts._audit_to_pr_pr import create_github_pr as create_github_pr

__all__ = [
    "_AUDIT_SEPARATOR",
    "_build_audit_cmd",
    "_build_audit_to_pr_parser",
    "_build_failed_checks_section",
    "_build_footer",
    "_build_passed_checks_section",
    "_build_raw_output_section",
    "_build_report_footer",
    "_build_report_header",
    "_build_summary_lines",
    "_build_violations_table",
    "_check_gh_cli",
    "_check_git_repo",
    "_count_violations_by_severity",
    "_create_pr_with_body",
    "_create_temp_branch",
    "_format_audit_error",
    "_format_audit_result",
    "_get_current_branch",
    "_handle_create_pr",
    "_handle_output",
    "_handle_stdin_mode",
    "_handle_stdout_output",
    "_parse_check_line",
    "_parse_failed_summary_line",
    "_process_audit_line",
    "_push_branch",
    "_resolve_head_branch",
    "_run_audit_and_generate_report",
    "_run_audit_workflow",
    "_severity_icon",
    "_write_body_to_tempfile",
    "create_github_pr",
    "format_audit_results",
    "format_audit_results_json",
    "format_pr_report",
    "main",
    "parse_audit_output",
    "run_governance_audit",
]


if __name__ == "__main__":
    sys.exit(main())
