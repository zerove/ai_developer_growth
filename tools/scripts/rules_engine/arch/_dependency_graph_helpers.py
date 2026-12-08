"""DependencyGraph 的纯 import 解析/匹配辅助函数。"""

from __future__ import annotations

import ast
import os
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import PurePosixPath


def _python_import_specifiers(content: str) -> list[str]:
    """用 ast 精确提取 Python import 说明符。"""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []
    specifiers: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            specifiers.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                specifiers.append("." * node.level + (node.module or ""))
            elif node.module:
                specifiers.append(node.module)
    return specifiers


def _python_candidates(specifier: str, importer_rel: str) -> list[str]:
    """Python import 说明符 → 可能的模块键。"""
    if not specifier.startswith("."):
        return [specifier.replace(".", "/"), specifier]
    level = len(specifier) - len(specifier.lstrip("."))
    rest = specifier[level:].replace(".", "/")
    parent = PurePosixPath(importer_rel).parent
    parts = [p for p in parent.parts if p not in (".", "/")]
    if level > 1:
        parts = parts[: len(parts) - (level - 1)] if len(parts) >= level - 1 else []
    prefix = "/".join(parts)
    if rest:
        return [f"{prefix}/{rest}" if prefix else rest]
    return [prefix] if prefix else []


def _js_candidates(specifier: str, importer_rel: str) -> list[str]:
    """JS/TS 相对 import → 可能的模块键 (含 ``/index`` 形式)。"""
    if not specifier.startswith("."):
        return []
    parent = PurePosixPath(importer_rel).parent
    target = os.path.normpath(str(parent / specifier)).replace(os.sep, "/")
    return [target, f"{target}/index"]


def _module_matches(module: str, pattern: str) -> bool:
    """模块路径是否匹配豁免模式 (支持 glob 与精确路径)。"""
    if pattern == module:
        return True
    return fnmatch(module, pattern)


def _matches_exclude(module: str, patterns: list[str]) -> bool:
    """模块路径是否命中排除模式 (``**/x.py`` 或 ``x.py`` 片段)。"""
    for pattern in patterns:
        if not pattern:
            continue
        if fnmatch(module, pattern) or fnmatch(module, f"*/{pattern.lstrip('*/')}"):
            return True
        if pattern.endswith("/") and module.startswith(pattern):
            return True
    return False


@dataclass
class CycleExemption:
    """已登记的循环豁免（存量债务, 附原因, 逐条可见）。"""

    modules: frozenset[str]
    reason: str = ""


def _parse_cycle_exemptions(raw: object) -> list[CycleExemption]:
    """解析 cycle_detection.exemptions 列表。"""
    if not isinstance(raw, list):
        return []
    exemptions: list[CycleExemption] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        modules = item.get("modules")
        if not isinstance(modules, list) or not modules:
            continue
        exemptions.append(
            CycleExemption(
                modules=frozenset(str(m) for m in modules),
                reason=str(item.get("reason", "")),
            )
        )
    return exemptions


def _is_exempted_cycle(cycle: list[str], exemptions: list[CycleExemption]) -> bool:
    """循环是否命中已登记的豁免。

    豁免的 ``modules`` 支持 glob (``parsers/*.py``): 环中**每个**模块都能被
    同一条豁免的某个模式匹配时才算豁免 —— 避免"沾边即豁免"。
    """
    if not exemptions:
        return False
    for exemption in exemptions:
        if not exemption.modules:
            continue
        if all(any(_module_matches(m, pattern) for pattern in exemption.modules) for m in cycle):
            return True
    return False
