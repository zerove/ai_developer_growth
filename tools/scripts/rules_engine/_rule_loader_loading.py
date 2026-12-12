"""rule_loader 规则加载：生成规则、哈希、common/universal/语言规则（拆分自 rule_loader）。

``rules_dir`` 一律经门面解析（调用时取门面当前属性），满足测试对
``rule_loader.rules_dir`` 的 monkeypatch 面；跨域调用同理经门面解析。
方法/函数体由 AST 段落逐字搬移，仅调用点改为经门面解析。
"""

from __future__ import annotations

import hashlib
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any


def _facade() -> Any:
    """解析当前导入别名下的门面模块（ADR-103 解析器模式）。

    经门面取属性可保住 monkeypatch 面：测试 patch 的是门面模块属性
    （``_DISK_CACHE_DIR``/``rules_dir`` 等），本子模块在调用时读到门面
    当前值。门面缺失时回退本模块（直接导入子模块的场景）。
    """
    return sys.modules.get(f"{__package__}.rule_loader") or sys.modules[__name__]


# ── 生成规则自动发现 ───────────────────────────────────────

_GENERATED_RULES_CACHE: dict[str, list[dict[str, Any]]] = {}


def _load_generated_rules(language: str) -> list[dict[str, Any]]:
    """从缓存目录加载 agent 生成的规则。

    生成规则存储在 ~/.config/adg/rules/generated/<language>/rules.d/anti_patterns.yml
    由 /generate-rules skill 创建。

    Returns:
        规则列表（空列表表示无生成规则）
    """
    if language in _facade()._GENERATED_RULES_CACHE:
        return _facade()._GENERATED_RULES_CACHE[language]

    try:
        from tools.scripts.rules_engine.rule_generator import load_generated_rules

        rules = load_generated_rules(language)
        _facade()._GENERATED_RULES_CACHE[language] = rules
        if rules:
            _facade().logger.info(f"Loaded {len(rules)} generated rules for '{language}'.")
        return rules
    except ImportError:
        return []
    except (AttributeError, OSError):
        return []


@lru_cache(maxsize=64)
def _rules_hash_cached(language: str, framework_dir_str: str, _cache_bust: int = 0) -> str:
    """Hash of rule files for cache invalidation (cached per (language, dir)).

    必须同时纳入语言规则与 common/security.yml：后者是合并进最终规则的
    输入之一，只哈希语言文件会导致 common 规则变更后缓存不失效。
    """
    framework_dir = Path(framework_dir_str)
    paths = [
        framework_dir / "languages" / language / "rules.d" / "anti_patterns.yml",
        framework_dir / "common" / "security.yml",
    ]
    if not any(path.exists() for path in paths):
        # ADR-092: 两文件皆缺失时返回空串——与 pipeline 原契约一致，
        # 表示「无可哈希的规则输入」，load_rules 的 cache_key 仍为 f"{lang}:"
        # 可正常工作。此前引擎恒返回空文件 sha256，与 pipeline 契约分叉。
        return ""
    digest = hashlib.sha256()
    try:
        for path in paths:
            if path.exists():
                digest.update(path.read_bytes())
                digest.update(b"\x00")
        return digest.hexdigest()
    except OSError:
        return ""


@lru_cache(maxsize=4)
def _load_common_rules_cached(framework_dir_str: str) -> dict[str, Any]:
    """Load common cross-language rules (cached by framework dir)."""
    framework_dir = Path(framework_dir_str)
    common_path = framework_dir / "common" / "security.yml"
    if not common_path.exists():
        return {}
    try:
        import yaml

        with open(common_path) as f:
            data = yaml.safe_load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, yaml.YAMLError):
        return {}


def _merge_common_rules(base: dict[str, Any], common: dict[str, Any]) -> dict[str, Any]:
    """Merge common rules into base, dropping rules the base supersedes."""
    base_patterns = base.get("anti_patterns", [])
    superseded = _facade()._superseded_rule_ids(base_patterns)
    if not superseded:
        return _facade()._merge_rules(base, common)
    filtered = dict(common)
    filtered["anti_patterns"] = [
        pattern for pattern in common.get("anti_patterns", []) if pattern.get("id") not in superseded
    ]
    return _facade()._merge_rules(base, filtered)


@lru_cache(maxsize=4)
def _load_universal_rules_cached(framework_dir_str: str) -> dict[str, Any]:
    """Load universal quality rules (cached by framework dir)."""
    framework_dir = Path(framework_dir_str)
    result: dict[str, Any] = {"anti_patterns": [], "thresholds": {}, "naming": {}}
    universal_path = framework_dir / "common" / "universal.yml"
    if universal_path.exists():
        try:
            import yaml

            with open(universal_path) as f:
                data = yaml.safe_load(f)
            if isinstance(data, dict):
                result = data
        except (OSError, yaml.YAMLError):
            pass  # universal rules optional
    common = _facade()._load_common_rules_cached(framework_dir_str)
    if common:
        result = _facade()._merge_common_rules(result, common)
    return result


def _rules_hash(language: str, framework_dir: Path | None = None) -> str:
    """Hash of rule file for cache invalidation (delegates to cached impl).

    每次调用经由 _cache_bust 计数绕过 lru_cache 陈旧值——规则文件在进程内
    被修改时必须能感知（ADR-092：委托 pipeline 后其契约要求 common 变更
    即失效）。文件内容哈希本身廉价（规则文件百级 KB），不走磁盘缓存层。
    """
    if framework_dir is None:
        framework_dir = _facade().rules_dir()
    _rules_hash.cache_bust_counter = getattr(_rules_hash, "cache_bust_counter", 0) + 1  # type: ignore[attr-defined]
    return _facade()._rules_hash_cached(language, str(framework_dir), _rules_hash.cache_bust_counter)  # type: ignore[attr-defined]


def _load_common_rules(framework_dir: Path | None = None) -> dict[str, Any]:
    """Load common cross-language rules (delegates to cached impl)."""
    if framework_dir is None:
        framework_dir = _facade().rules_dir()
    return _facade()._load_common_rules_cached(str(framework_dir))


def _load_universal_rules(framework_dir: Path | None = None) -> dict[str, Any]:
    """Load universal quality rules (delegates to cached impl)."""
    if framework_dir is None:
        framework_dir = _facade().rules_dir()
    return _facade()._load_universal_rules_cached(str(framework_dir))


def _try_load_yaml(rule_path: Path, framework_dir: Path) -> dict[str, Any] | None:
    """Try to load rules from YAML file, return None if failed."""
    try:
        import yaml
    except ImportError:
        # PyYAML not available - use universal rules
        _facade().logger.info("Warning: PyYAML not installed. Using universal rules.", file=sys.stderr)
        return None

    if not rule_path.exists():
        return None

    try:
        with open(rule_path) as f:
            data = yaml.safe_load(f)
    except (OSError, yaml.YAMLError):
        return None

    result = data if isinstance(data, dict) else {}

    # Load common cross-language rules
    common = _facade()._load_common_rules(framework_dir)
    if common:
        result = _facade()._merge_common_rules(result, common)

    # Load generated rules (from /generate-rules skill)
    # Note: language detection would be needed here, but we don't have it
    # This is handled at the call site

    return result


def _load_language_rules_with_fallback(language: str, framework_dir: Path) -> dict[str, Any]:
    """Load rules for a language with fallback strategies."""
    rule_path = framework_dir / "languages" / language / "rules.d" / "anti_patterns.yml"

    # Try to load from YAML file
    result = _facade()._try_load_yaml(rule_path, framework_dir)
    if result is not None:
        return result

    # Language not in our database - try generated rules, then universal
    generated = _facade()._load_generated_rules(language)
    if generated:
        _facade().logger.info(f"Loaded {len(generated)} generated rules for '{language}'.")
        result = {"anti_patterns": generated}
        common = _facade()._load_common_rules(framework_dir)
        if common:
            result = _facade()._merge_common_rules(result, common)
        return result

    _facade().logger.info(
        f"No specific rules for '{language}', using universal quality rules.",
        file=sys.stderr,
    )
    return _facade()._load_universal_rules(framework_dir)


def _get_embedded_rules(language: str) -> dict[str, Any]:
    """Fallback embedded rules when YAML files are unavailable."""
    common_anti_patterns: list[dict[str, Any]] = [
        {
            "id": f"{_facade()._rule_id_prefix(language)}-eval-exec",
            "name": "Use of eval/exec",
            "severity": "error",
            "category": "security",
            "pattern": r"\beval\s*\(|\bexec\s*\(",
            "message": "eval/exec are security risks",
            "fix_hint": "Find a safer alternative",
        },
        {
            "id": f"{_facade()._rule_id_prefix(language)}-hardcoded-secret",
            "name": "Hardcoded secret",
            "severity": "error",
            "category": "security",
            "pattern": r'(?:password|secret|api_key|token)\s*=\s*["\'][^"\']+["\']',
            "message": "Hardcoded secrets are a security vulnerability",
            "fix_hint": "Use environment variables",
        },
    ]
    return {"anti_patterns": common_anti_patterns, "thresholds": {}, "naming": {}}
