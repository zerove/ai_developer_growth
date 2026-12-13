"""输出执行簇（拆分自 cmd_check 门面，ADR-135）。

``get_setting``/``check_file`` 经门面解析（``_facade``，ADR-103
范式），保 monkeypatch 面；同簇互调经门面解析。
"""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING, Any

from ._shared import (
    Issue,
    Path,
    _attach_docs_to_issues,
    _check_files_parallel,
    _check_python_complexity,
    _collect_check_files,
    _format_human,
    _format_json,
    _format_sarif,
    _make_check_error_issue,
    _record_trend,
    _send_dingtalk_notification,
    _send_slack_notification,
)

if TYPE_CHECKING:
    from tools.scripts.adg_cli._cache import FileCheckCache

_DEFAULT_JOBS = 4


def _facade() -> Any:
    """解析 cmd_check 门面模块（ADR-103 解析器模式）。"""
    return sys.modules.get("tools.scripts.adg_cli.commands.cmd.cmd_check") or sys.modules[__name__]


def _resolve_jobs(args: argparse.Namespace) -> int:
    """解析并行度：显式 --jobs > [tool.adg].jobs > 4。

    - 显式 `--jobs N`（N > 0）优先，用户指定即生效；
    - 未指定或 <=0 时读 `[tool.adg].jobs`（`app_config.get_setting`）；
    - 配置非法（非数字、<=0）回退默认 4，不让脏配置阻断检查。
    """
    explicit = getattr(args, "jobs", None)
    if explicit is not None:
        try:
            parsed_explicit = int(explicit)
        except (TypeError, ValueError):
            parsed_explicit = 0
        if parsed_explicit > 0:
            return parsed_explicit

    try:
        configured = int(str(_facade().get_setting("jobs", default=_DEFAULT_JOBS)).strip())
    except (TypeError, ValueError):
        return _DEFAULT_JOBS
    return configured if configured > 0 else _DEFAULT_JOBS


def _handle_post_check_actions(all_issues: list[Issue], target: Path, language: str, args: argparse.Namespace) -> None:
    """Handle post-check actions: docs, trend recording, notifications."""
    # Attach knowledge base docs if requested
    if getattr(args, "with_docs", False):
        _attach_docs_to_issues(all_issues)

    # Record trend if requested
    if getattr(args, "trend", False):
        _record_trend(target if target.is_dir() else target.parent, all_issues, language)

    # Send notification if requested
    notify_url = getattr(args, "notify", None)
    if notify_url:
        project_name = getattr(args, "project", ".")
        if notify_url.startswith("slack://"):
            webhook_url = notify_url.replace("slack://", "https://hooks.slack.com/services/")
            _send_slack_notification(webhook_url, all_issues, language, project_name)
        elif notify_url.startswith("dingtalk://"):
            webhook_url = notify_url.replace("dingtalk://", "https://oapi.dingtalk.com/robot/send?access_token=")
            _send_dingtalk_notification(webhook_url, all_issues, language, project_name)
        else:
            print("Warning: Unsupported --notify scheme; use slack:// or dingtalk://", file=sys.stderr)


def _output_results(
    all_issues: list[Issue],
    language: str,
    framework: str | None,
    files_count: int,
    jobs: int,
    args: argparse.Namespace,
    cache_meta: dict[str, object] | None = None,
) -> None:
    """Output check results in requested format."""
    sarif = getattr(args, "sarif", False)
    if sarif:
        print(_format_sarif(all_issues, language, framework))
    elif args.json:
        check_errors = sum(1 for i in all_issues if getattr(i, "rule_id", "") in ("check-error", "file-check-error"))
        meta = {
            "files_checked": files_count,
            "jobs": jobs,
            "check_errors": check_errors,
            "failed_files": check_errors,  # ADR-078: check-error 表示文件检查失败/未可信检查
            # adg check 使用 adg_cli.check 路径（非 rules_engine checker cache）；无缓存能力时显式标记
            **(cache_meta if cache_meta is not None else _facade()._cache_meta(None)),
        }
        print(_format_json(all_issues, language, framework, files_count, meta=meta))
    else:
        print(_format_human(all_issues, language, framework, files_count))


def _prepare_check_config(
    target: Path, args: argparse.Namespace, project_config: dict[str, object]
) -> tuple[str, str | None, list[Path]]:
    """Prepare configuration for check command."""
    files, detected = _collect_check_files(target, args, project_config)

    language = args.lang or detected.get("language", "unknown")
    framework = getattr(args, "framework", None) or detected.get("framework")

    # Use framework hint from config if not detected
    if not framework:
        hints = project_config.get("framework_hints", {})
        if isinstance(hints, dict):
            framework = hints.get(language)

    return language, framework, files


def _run_checks(
    files: list[Path],
    rules: dict[str, object],
    severity: str,
    jobs: int,
    cache: FileCheckCache | None = None,
) -> list[Issue]:
    """Run checks on files, either parallel or sequential.

    单个文件检查失败会变成 `check-error` error 级 Issue（ADR-078），
    保证并行与串行对同一输入给出相同的退出码。
    """
    if jobs > 1 and len(files) > 1:
        return _check_files_parallel(files, rules, severity, jobs, cache=cache)
    else:
        all_issues: list[Issue] = []
        for fp in files:
            try:
                if cache is not None:
                    issues, _cache_hit = cache.check_file(fp, rules, severity, _facade().check_file)
                else:
                    issues = _facade().check_file(fp, rules, severity)
                all_issues.extend(issues)
            except Exception as exc:  # noqa: BLE001 - 崩溃必须留痕, 不得静默跳过
                all_issues.append(_make_check_error_issue(fp, exc))
        return all_issues


def _run_complexity_checks(files: list[Path], severity: str, max_cc: int) -> list[Issue]:
    """Run cyclomatic complexity gate on Python files (--complexity)."""
    all_issues: list[Issue] = []
    for fp in files:
        if fp.suffix != ".py":
            continue
        try:
            content = fp.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        all_issues.extend(_check_python_complexity(fp, content.split("\n"), severity, max_cc))
    return all_issues
