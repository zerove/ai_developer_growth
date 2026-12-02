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
    """从 dirpath 向上查找最近的 .adg/rules.yml。"""
    if not dirpath:
        return None
    search_path = dirpath.resolve() if isinstance(dirpath, Path) else Path(dirpath).resolve()
    visited: set[Path] = set()
    while search_path and search_path not in visited:
        visited.add(search_path)
        candidate = search_path / ".adg" / "rules.yml"
        if candidate.exists():
            return candidate
        search_path = search_path.parent
    return None


def load_project_config(dirpath: Path | None = None) -> dict[str, Any]:
    """Load project-level ADG configuration.

    Looks for:
    1. .adg/rules.yml in project root
    2. ~/.config/adg/rules.yml as global config

    Returns merged configuration with project overriding global.

    解析走 `_load_yaml` (PyYAML 优先, ImportError 时回退 `_simple_yaml_parse`),
    保证有/无 PyYAML 两种环境都能正确加载 `custom_rules`。
    """
    from tools.scripts.adg_cli.detect import _load_yaml

    config: dict[str, Any] = {
        "custom_rules": [],
        "skip_patterns": [],
        "severity_overrides": {},
        "framework_hints": {},
    }

    # Load global config first
    global_config_path = Path.home() / ".config" / "adg" / "rules.yml"
    if global_config_path.exists():
        try:
            global_config = _normalize_custom_rules_keys(_load_yaml(global_config_path))
            config = _merge_config(config, global_config)
        except (OSError, yaml.YAMLError):
            pass  # global config optional

    # Load project config (overrides global).
    project_config_path = _find_project_config_path(dirpath)
    if project_config_path:
        try:
            project_config = _normalize_custom_rules_keys(_load_yaml(project_config_path))
            config = _merge_config(config, project_config)
        except (OSError, yaml.YAMLError):
            pass  # project config optional

    return config


def _normalize_custom_rules_keys(parsed: dict[str, Any]) -> dict[str, Any]:
    """把 legacy `anti_patterns` key 归一化并入 canonical `custom_rules`.

    关键: 不得整体覆盖 —— 文件若同时含两个 key, 旧实现
    (`project_config["custom_rules"] = project_config.pop("anti_patterns")`)
    会用 legacy 列表把已加载的 custom_rules 清空。
    """
    result = dict(parsed)
    legacy = result.pop("anti_patterns", None)
    if legacy:
        result["custom_rules"] = list(result.get("custom_rules") or []) + list(legacy)
    return result


def _merge_config(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Merge two configuration dictionaries."""
    result = base.copy()
    for key, value in override.items():
        if key in result:
            if isinstance(result[key], list) and isinstance(value, list):
                result[key] = result[key] + value
            elif isinstance(result[key], dict) and isinstance(value, dict):
                result[key].update(value)
            else:
                result[key] = value
        else:
            result[key] = value
    return result
