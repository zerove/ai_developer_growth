"""config.loader 环境变量覆盖域真源（拆分自 loader.py）：环境变量路径解析与覆盖应用。"""

from __future__ import annotations

import os
from typing import Any

from ._loader_merge import _dataclass_to_dict
from ._loader_resolver import _resolve_attr
from .models import GovernanceConfig


def _known_sections() -> set[str]:
    """已知的配置节点名 (用于环境变量路径分割)。"""
    return {
        "languages",
        "default_tools",
        "exceptions",
        "quality_gates",
        "qualitygates",
        "baseline",
        "secrets",
        "supply_chain",
        "supplychain",
        "cache",
        "parallel",
        "output",
        "git_hooks",
        "githooks",
        "metrics",
        "custom",
    }


def _parse_env_path(env_key: str, prefix: str) -> list[str]:
    """解析 JCODE_GOVERNANCE_PARALLEL_MAX_WORKERS -> ["parallel", "max_workers"]。"""
    path_str = env_key[len(prefix) :].lower()
    known_sections = _resolve_attr("_known_sections")()

    # 找到第一个匹配的 section
    section = None
    rest = ""
    for known in known_sections:
        if path_str.startswith(known + "_"):
            section = known
            rest = path_str[len(known) + 1 :]
            break
        elif path_str == known:
            section = known
            rest = ""
            break

    if section is None:
        # 没有匹配的 section，按下划线分割第一个作为 section
        parts = path_str.split("_", 1)
        section = parts[0]
        rest = parts[1] if len(parts) > 1 else ""

    path_parts = [section]
    if rest:
        if rest in _resolve_attr("_KNOWN_COMPOUND_KEYS"):
            path_parts.append(rest)
        else:
            # 否则按下划线分割
            path_parts.extend(rest.split("_"))
    return path_parts


_KNOWN_COMPOUND_KEYS = {
    "max_workers",
    "max_size_mb",
    "ttl_hours",
    "entropy_threshold",
    "min_coverage_overall",
    "min_coverage_changed",
    "max_critical",
    "max_high",
    "max_medium",
    "max_critical_vulns",
    "max_high_vulns",
    "prometheus_port",
    "push_gateway",
    "retention_days",
    "version_flag",
    "severity_threshold",
    "install_hint",
    "config_file",
    "key_factors",
    "sarif_output",
    "junit_output",
    "sbom_format",
    "sbom_output",
    "vulnerability_sources",
    "allowed_licenses",
    "denied_licenses",
    "trusted_publishers",
    "allowlist",
    "rules",
    "exclude",
    "include",
    "pre_commit",
    "pre_push",
    "commit_msg",
    "prepare_commit_msg",
    "run_on_partial_staging",
    "skip_on_merge_commit",
    "skip_on_fixup_commit",
    "scan_workspace",
    "scan_git_history",
    "scan_pr_diff",
    "scan_containers",
    "verify_active",
    "auto_update",
    "update_on_success",
    "compare_against",
    "fail_on_new",
    "require_zero_new_errors",
    "require_zero_new_warnings",
    "max_new_errors",
    "max_new_warnings",
    "allow_secrets",
    "allow_exceptions",
    "require_approval_for_exceptions",
    "baseline_branch",
    "generate_sbom",
    "verify_signatures",
    "enabled",
    "paths",
    "thresholds",
    "tools",
    "per_category",
    "verbose",
    "show_passed",
    "summary_only",
    "format",
}


def _set_nested_value(config_dict: dict[str, Any], path_parts: list[str], env_value: str) -> None:
    """导航嵌套字典并设置类型转换后的值。"""
    current = config_dict
    for i, part in enumerate(path_parts):
        if i == len(path_parts) - 1:
            # 尝试类型转换
            if env_value.lower() in ("true", "false"):
                current[part] = env_value.lower() == "true"
            elif env_value.isdigit():
                current[part] = int(env_value)
            else:
                try:
                    current[part] = float(env_value)
                except ValueError:
                    current[part] = env_value
        else:
            if part not in current:
                current[part] = {}
            current = current[part]


def _apply_env_overrides(config: GovernanceConfig) -> GovernanceConfig:
    """应用环境变量覆盖

    格式: JCODE_GOVERNANCE_<SECTION>_<KEY>=value
    例如: JCODE_GOVERNANCE_PARALLEL_MAX_WORKERS=8
          JCODE_GOVERNANCE_LANGUAGES_PYTHON_ENABLED=false
    """
    config_dict = _dataclass_to_dict(config)

    prefix = "JCODE_GOVERNANCE_"
    for env_key, env_value in os.environ.items():
        if not env_key.startswith(prefix):
            continue
        path_parts = _resolve_attr("_parse_env_path")(env_key, prefix)
        _resolve_attr("_set_nested_value")(config_dict, path_parts, env_value)

    return _resolve_attr("_dict_to_config")(config_dict)


__all__ = ["_KNOWN_COMPOUND_KEYS", "_apply_env_overrides", "_known_sections", "_parse_env_path", "_set_nested_value"]
