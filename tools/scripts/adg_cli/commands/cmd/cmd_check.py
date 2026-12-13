"""adg check 命令（门面，ADR-135 拆分）。

实现真源按簇拆分至同目录子模块:
- ``_cmd_check_rules`` 规则加载净化簇 (_load_and_merge_rules 等)
- ``_cmd_check_cache`` 缓存簇 (_resolve_cache_db_path/_build_cache/_cache_meta)
- ``_cmd_check_exec`` 输出执行簇 (_resolve_jobs/_run_checks 等)
- ``_cmd_check_flags`` 布尔开关辅助 (预存, 未触碰)

兼容铁律: 本门面显式绑定全部原顶层符号 (``__all__``);
``load_rules_for_language``/``load_framework_rules`` 为门面模块属性, 子模块
调用时经门面解析 (_facade, ADR-103 范式), 故测试对门面属性的 patch/setattr
(loaders/check_file/FileCheckCache/get_setting/_run_checks) 均可达。
"""

from __future__ import annotations

import argparse
import sys

from tools.scripts.adg_cli._cache import FileCheckCache as FileCheckCache
from tools.scripts.adg_cli.commands.cmd._cmd_check_cache import _build_cache as _build_cache
from tools.scripts.adg_cli.commands.cmd._cmd_check_cache import _cache_meta as _cache_meta
from tools.scripts.adg_cli.commands.cmd._cmd_check_cache import _resolve_cache_db_path as _resolve_cache_db_path
from tools.scripts.adg_cli.commands.cmd._cmd_check_exec import _DEFAULT_JOBS as _DEFAULT_JOBS
from tools.scripts.adg_cli.commands.cmd._cmd_check_exec import _handle_post_check_actions as _handle_post_check_actions
from tools.scripts.adg_cli.commands.cmd._cmd_check_exec import _output_results as _output_results
from tools.scripts.adg_cli.commands.cmd._cmd_check_exec import _prepare_check_config as _prepare_check_config
from tools.scripts.adg_cli.commands.cmd._cmd_check_exec import _resolve_jobs as _resolve_jobs
from tools.scripts.adg_cli.commands.cmd._cmd_check_exec import _run_checks as _run_checks
from tools.scripts.adg_cli.commands.cmd._cmd_check_exec import _run_complexity_checks as _run_complexity_checks
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import (
    _CUSTOM_RULE_ID_RECOMMENDED_RE as _CUSTOM_RULE_ID_RECOMMENDED_RE,
)
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import _RULE_DISABLE_VALUES as _RULE_DISABLE_VALUES
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import _apply_severity_overrides as _apply_severity_overrides
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import _load_and_merge_rules as _load_and_merge_rules
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import _normalize_custom_rule as _normalize_custom_rule
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import (
    _sanitize_custom_rule_patterns as _sanitize_custom_rule_patterns,
)
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import (
    _strict_custom_rule_ids_enabled as _strict_custom_rule_ids_enabled,
)
from tools.scripts.adg_cli.commands.cmd._cmd_check_rules import _validate_custom_rule_id as _validate_custom_rule_id
from tools.scripts.app_config import get_setting as get_setting

from ._shared import (
    Path as Path,
)
from ._shared import (
    check_file as check_file,
)
from ._shared import (
    load_framework_rules as load_framework_rules,
)
from ._shared import (
    load_project_config as load_project_config,
)
from ._shared import (
    load_rules_for_language as load_rules_for_language,
)

__all__ = [
    "_CUSTOM_RULE_ID_RECOMMENDED_RE",
    "_DEFAULT_JOBS",
    "_RULE_DISABLE_VALUES",
    "_apply_severity_overrides",
    "_build_cache",
    "_cache_meta",
    "_handle_post_check_actions",
    "_load_and_merge_rules",
    "_normalize_custom_rule",
    "_output_results",
    "_prepare_check_config",
    "_resolve_cache_db_path",
    "_resolve_jobs",
    "_run_checks",
    "_run_complexity_checks",
    "_sanitize_custom_rule_patterns",
    "_strict_custom_rule_ids_enabled",
    "_validate_custom_rule_id",
    "FileCheckCache",
    "check_file",
    "cmd_check",
    "get_setting",
    "load_framework_rules",
    "load_project_config",
    "load_rules_for_language",
    "Path",
]


def cmd_check(args: argparse.Namespace) -> int:
    """Check code against rules."""
    target = Path(args.path).resolve()

    # Load project configuration
    project_config = load_project_config(target if target.is_dir() else target.parent)

    language, framework, files = _prepare_check_config(target, args, project_config)

    if language == "unknown":
        print("Error: Could not detect language. Use --lang to specify.", file=sys.stderr)
        return 1

    if not files:
        return 0

    # Load rules
    rules = _load_and_merge_rules(language, framework, project_config)

    # Check files（P-01: 默认按 [tool.adg].jobs 并行，而非硬编码串行）
    jobs = _resolve_jobs(args)

    # 增量缓存（ADR-082）：默认关闭；显式 --cache 时复用 CheckStore 缓存结果
    cache, cache_failure = _build_cache(args, rules, args.severity, target)
    try:
        all_issues = _run_checks(files, rules, args.severity, jobs, cache=cache)
    finally:
        if cache is not None:
            cache.close()

    # Cyclomatic complexity gate (--complexity)
    if getattr(args, "complexity", False):
        max_cc = getattr(args, "max_cc", 10)
        all_issues.extend(_run_complexity_checks(files, args.severity, max_cc))

    # Output
    _output_results(all_issues, language, framework, len(files), jobs, args, _cache_meta(cache, cache_failure))

    # Handle post-check actions
    _handle_post_check_actions(all_issues, target, language, args)

    has_errors = any(i.severity == "error" for i in all_issues)
    return 1 if has_errors else 0
