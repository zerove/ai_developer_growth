"""rule_loader 域规则加载（拆分自 rule_loader，见 ADR-099~105 波次）。

方法/函数体由 AST 段落逐字搬移；``rules_dir`` 与同域 helper 经门面解析。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


def _facade() -> Any:
    """解析当前导入别名下的门面模块（ADR-103 解析器模式）。

    经门面取属性可保住 monkeypatch 面：测试 patch 的是门面模块属性
    （``_DISK_CACHE_DIR``/``rules_dir`` 等），本子模块在调用时读到门面
    当前值。门面缺失时回退本模块（直接导入子模块的场景）。
    """
    return sys.modules.get(f"{__package__}.rule_loader") or sys.modules[__name__]


def _find_active_domains(project_path: Path) -> list[str]:
    """Find active domains from project configuration files."""
    config_sources = [
        project_path / ".adg" / "config.yml",
        project_path / ".jcode" / "config.yml",
    ]

    for config_path in config_sources:
        if config_path.exists():
            try:
                import yaml

                data = yaml.safe_load(config_path.read_text())
                domains = data.get("domains", []) if isinstance(data, dict) else []
                return list(domains) if isinstance(domains, list) else []
            except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError, TypeError, AttributeError) as exc:  # noqa: BLE001 -- 解析域配置 yaml 边界，失败记 debug 跳过（含 yaml.YAMLError：PyYAML 解析错误非 ValueError 子类）
                _facade().logger.debug(f"Skipped unreadable domain config {config_path}: {exc}")
    return []


def _load_domain_rule_file(domains_dir: Path, domain: str) -> list[dict[str, Any]]:
    """Load anti-patterns from a domain rule file."""
    rule_file = domains_dir / f"{domain}.yml"
    if not rule_file.exists():
        return []

    try:
        import yaml

        data = yaml.safe_load(rule_file.read_text())
        patterns = data.get("anti_patterns", []) if isinstance(data, dict) else []
        return list(patterns) if isinstance(patterns, list) else []
    except (OSError, yaml.YAMLError):
        return []


def load_domain_rules(project_path: Path, framework_dir: Path | None = None) -> dict[str, Any]:
    """Load domain-specific rules based on project configuration.

    Reads .adg/config.yml for `domains:` field and loads matching
    rule files from ai-dev-framework/domains/{domain}.yml.

    Args:
        project_path: Project root directory.
        framework_dir: Framework root directory.

    Returns:
        Dict with 'anti_patterns' key containing domain rules.
    """
    result: dict[str, Any] = {"anti_patterns": []}

    fd = framework_dir or _facade().rules_dir()
    domains_dir = fd / "domains"

    active_domains = _facade()._find_active_domains(project_path)

    for domain in active_domains:
        patterns = _facade()._load_domain_rule_file(domains_dir, domain)
        result["anti_patterns"].extend(patterns)

    return result
