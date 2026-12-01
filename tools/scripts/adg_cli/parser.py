from __future__ import annotations

import argparse
from collections.abc import Callable

try:  # python -m tools.scripts.adg_cli.parser
    from tools.scripts.adg_cli import _parser_subcommands as _subcommands
except ModuleNotFoundError:  # python tools/scripts/adg_cli/parser.py
    import _parser_subcommands as _subcommands  # type: ignore[no-redef]

# 保留原模块公开/私有导入名；实际构建逻辑在 _parser_subcommands。
_add_base_check_parser = _subcommands._add_base_check_parser
_add_check_filter_args = _subcommands._add_check_filter_args
_add_detect_parser = _subcommands._add_detect_parser
_add_list_rules_parser = _subcommands._add_list_rules_parser
_add_install_hooks_parser = _subcommands._add_install_hooks_parser
_add_report_parser = _subcommands._add_report_parser
_add_fix_parser = _subcommands._add_fix_parser
_add_rule_parser = _subcommands._add_rule_parser
_add_trend_parser = _subcommands._add_trend_parser
_add_notify_parser = _subcommands._add_notify_parser
_add_html_report_parser = _subcommands._add_html_report_parser
_add_recommend_parser = _subcommands._add_recommend_parser
_add_lsp_parser = _subcommands._add_lsp_parser
_add_dashboard_parser = _subcommands._add_dashboard_parser
_add_marketplace_parser = _subcommands._add_marketplace_parser
_add_monorepo_parser = _subcommands._add_monorepo_parser
_add_bench_parser = _subcommands._add_bench_parser
_add_cicd_parser = _subcommands._add_cicd_parser
_add_pattern_learner_parser = _subcommands._add_pattern_learner_parser

_CommandSpec = tuple[str, Callable[..., None]]

# 子命令注册表：新增子命令只需在此登记（builder 签名固定），
# `_build_parser` 据此统一装配，避免核心命令与新增命令散落在装配逻辑本体中。
_COMMAND_BUILDERS: tuple[_CommandSpec, ...] = (
    ("check", _add_base_check_parser),
    ("detect", _add_detect_parser),
    ("list-rules", _add_list_rules_parser),
    ("install-hooks", _add_install_hooks_parser),
    ("report", _add_report_parser),
    ("fix", _add_fix_parser),
    ("rule", _add_rule_parser),
    ("trend", _add_trend_parser),
    ("notify", _add_notify_parser),
    ("html-report", _add_html_report_parser),
    ("recommend", _add_recommend_parser),
    ("lsp", _add_lsp_parser),
    ("dashboard", _add_dashboard_parser),
    ("marketplace", _add_marketplace_parser),
    ("monorepo", _add_monorepo_parser),
    ("bench", _add_bench_parser),
    ("cicd", _add_cicd_parser),
    ("pattern-learner", _add_pattern_learner_parser),
)


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog="adg",
        description="ADG - AI Developer Governance CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    for command, builder in _COMMAND_BUILDERS:
        builder(sub)

    return parser
