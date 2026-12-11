"""Core types, constants, and shared helpers for ADG CLI."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import yaml

from tools.scripts.adg_cli._core_data import _DEFAULT_PRE_COMMIT_HOOK as _DEFAULT_PRE_COMMIT_HOOK
from tools.scripts.adg_cli._core_data import _DEFAULT_PRE_PUSH_HOOK as _DEFAULT_PRE_PUSH_HOOK
from tools.scripts.adg_cli._core_data import FIX_RULES as FIX_RULES
from tools.scripts.adg_cli._paths import MAX_FILES as MAX_FILES
from tools.scripts.adg_cli._paths import SKIP_DIRS as SKIP_DIRS
from tools.scripts.adg_cli._paths import SKIP_DIRS_ALL as SKIP_DIRS_ALL
from tools.scripts.adg_cli._paths import is_skipped_dir as is_skipped_dir
from tools.scripts.rules_engine.models import Issue as _CanonicalIssue

# ── Configuration ──
_ADG_HOME = Path(os.environ.get("ADG_HOME", Path.home() / ".config" / "adg"))
_RULES_PATH = _ADG_HOME / "rules"


def _get_rules_path() -> Path:
    """Get the rules directory, preferring config, falling back to source.

    Candidate order: ADG_RULES_DIR env -> GITHUB_WORKSPACE/ai-dev-framework
    -> cwd/ai-dev-framework -> ~/.config/adg/rules.
    This makes the CLI work both locally and in CI checkouts.
    """
    env_rules = os.environ.get("ADG_RULES_DIR")
    workspace = os.environ.get("GITHUB_WORKSPACE")
    candidates: list[Path] = []
    if env_rules:
        candidates.append(Path(env_rules))
    if workspace:
        candidates.append(Path(workspace) / "ai-dev-framework")
    candidates.append(Path.cwd() / "ai-dev-framework")
    candidates.append(_RULES_PATH)

    for p in candidates:
        if p.exists() and (p / "languages").exists():
            return p
    checked = ", ".join(str(p) for p in candidates)
    print(f"Error: Rules not found (checked: {checked})", file=sys.stderr)
    sys.exit(1)


SKIP_EXTENSIONS = {
    ".min.js",
    ".min.css",
    ".map",
    ".lock",
    ".sum",
    ".pyc",
    ".pyo",
    ".class",
    ".o",
    ".so",
    ".dll",
    ".exe",
    ".bin",
    ".dat",
    ".db",
}


class Issue(_CanonicalIssue):
    """Represents a single code quality issue (CLI adapter).

    字段语义、``to_dict()`` 与 ``rules_engine.models.Issue`` 完全一致，
    仅保留 CLI 历史位置参数顺序 ``(…, line, column, message, fix_hint)``。
    规范模型的位置顺序是 ``(…, line, message, fix_hint, explanation,
    context_role, column)``，两者混用会静默错位，因此这里显式重排一次，
    其余行为全部继承，避免两套 Issue 模型继续漂移。新代码建议用关键字参数。
    """

    def __init__(
        self,
        rule_id: str,
        severity: str,
        category: str,
        file: str,
        line: int,
        column: int = 0,
        message: str = "",
        fix_hint: str = "",
        related_docs: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(
            rule_id=rule_id,
            severity=severity,
            category=category,
            file=file,
            line=line,
            message=message,
            fix_hint=fix_hint,
            column=column,
            related_docs=[] if related_docs is None else related_docs,
        )


# ── Knowledge Base Docs Lookup ─────────────────────────────


def _attach_docs_to_issues(issues: list[Issue]) -> None:
    """Attach related documentation links to issues from the mapping cache."""
    _adg_docs_mapping = Path(__file__).resolve().parent.parent.parent.parent / ".jcode" / "rule-docs-mapping.json"
    if not _adg_docs_mapping.exists():
        return
    try:
        mapping = json.loads(_adg_docs_mapping.read_text())
    except (OSError, json.JSONDecodeError):
        return
    for issue in issues:
        docs = mapping.get(issue.rule_id)
        if docs:
            issue.related_docs = docs


# Fix rules: pattern_id -> (regex_pattern, replacement)


def _severity_rank(severity: str) -> int:
    """Return numeric rank for severity comparison."""
    return {"error": 0, "warning": 1, "info": 2}.get(severity, 3)


def _make_issue(filepath: Path, line: int, column: int, pattern_def: dict[str, Any]) -> Issue:
    """Create an Issue from a pattern definition."""
    return Issue(
        rule_id=pattern_def.get("id", "unknown"),
        severity=pattern_def.get("severity", "warning"),
        category=pattern_def.get("category", "anti-pattern"),
        file=str(filepath),
        line=line,
        column=column,
        message=pattern_def.get("message", "Anti-pattern detected"),
        fix_hint=pattern_def.get("fix_hint", ""),
    )


def _find_project_config_path(dirpath: Path | None) -> Path | None:
    """委托 `_config_loader.find_project_config_path`（ADR-095）。"""
    from tools.scripts._config_loader import find_project_config_path

    return find_project_config_path(dirpath)


def load_project_config(dirpath: Path | None = None) -> dict[str, Any]:
    """委托 `_config_loader.load_project_config`（ADR-095 真源）。"""
    from tools.scripts._config_loader import load_project_config as _load

    return _load(dirpath)


def _normalize_custom_rules_keys(parsed: dict[str, Any]) -> dict[str, Any]:
    """委托 `_config_loader.normalize_custom_rules_keys`（ADR-095）。"""
    from tools.scripts._config_loader import normalize_custom_rules_keys

    return normalize_custom_rules_keys(parsed)


def _merge_config(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """委托 `_config_loader.merge_project_configs`（ADR-095）。"""
    from tools.scripts._config_loader import merge_project_configs

    return merge_project_configs(base, override)
