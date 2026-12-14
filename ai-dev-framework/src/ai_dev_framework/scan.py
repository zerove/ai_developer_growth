"""
adg scan — 文件级反模式扫描模块

读取文件，按语言加载 ADG 规则目录中的 anti-patterns，
自动应用 common/security.yml + universal.yml 跨语言规则。

Usage:
    from ai_dev_framework.scan import scan_file
    issues = scan_file("src/main.py")
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ai_dev_framework import _scan_rules
from ai_dev_framework._scan_rules import (
    _detect_language,
    _load_project_rules,
    _load_yaml_rules,
    _merge_rules_with_overlay,
    _superseded_rule_ids,
    _without_superseded,
)
from ai_dev_framework.redos import is_dangerous

# 门面再导出：测试猴补 _RULES_HOME/_PROJECT_LANGUAGES，调前同步回子模块
_RULES_HOME = _scan_rules._RULES_HOME
_PROJECT_LANGUAGES = _scan_rules._PROJECT_LANGUAGES
_EXTENSION_MAP = _scan_rules._EXTENSION_MAP
_orig_load_rules_for_language = _scan_rules._load_rules_for_language


def _sync_rule_paths() -> None:
    """把门面当前 _RULES_HOME/_PROJECT_LANGUAGES 同步到子模块 globals"""
    _scan_rules._RULES_HOME = globals()["_RULES_HOME"]
    _scan_rules._PROJECT_LANGUAGES = globals()["_PROJECT_LANGUAGES"]


def _load_rules_for_language(lang: str) -> list[dict[str, Any]]:
    _sync_rule_paths()
    return _orig_load_rules_for_language(lang)


_load_rules_for_language.__module__ = __name__
for _fn in (
    _detect_language,
    _load_project_rules,
    _load_yaml_rules,
    _merge_rules_with_overlay,
    _superseded_rule_ids,
    _without_superseded,
):  # noqa: E501
    _fn.__module__ = __name__
del _fn


@dataclass
class ScanIssue:
    """扫描发现的问题"""

    file: str
    line: int
    column: int
    rule_id: str
    severity: str
    category: str
    message: str
    fix_hint: str = ""


@dataclass
class ScanResult:
    """扫描结果"""

    file: str
    language: str
    issues: list[ScanIssue] = field(default_factory=list)
    passed: bool = True
    error: str | None = None
    # 非致命提示(如规则因 ReDoS 风险被跳过)。与 error 分开: 跳过一条规则不应
    # 让扫描失败, 但也不该悄无声息。
    warnings: list[str] = field(default_factory=list)


def _should_exclude(filepath: str | Path, exclude_files: list[str]) -> bool:
    """检查文件是否在排除列表中"""
    p = Path(filepath)
    fname = p.name
    for pat in exclude_files:
        if pat == fname or pat in str(p):
            return True
        # glob match
        if "*" in pat:
            import fnmatch

            if fnmatch.fnmatch(fname, pat) or fnmatch.fnmatch(str(p), pat):
                return True
    return False


def _read_file_content(p: Path, result: ScanResult) -> str | None:
    """读取文件；失败时填充 result.error/passed 并返回 None"""
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        result.error = f"Read error: {e}"
        result.passed = False
        return None


def _make_issue(p: Path, rule: dict[str, Any], line: int, col: int) -> ScanIssue:
    return ScanIssue(
        file=str(p),
        line=line,
        column=col,
        rule_id=rule.get("id", "unknown"),
        severity=rule.get("severity", "warning"),
        category=rule.get("category", "general"),
        message=rule.get("message", ""),
        fix_hint=rule.get("fix_hint", ""),
    )


def _check_rule_gate(rule: dict[str, Any], result: ScanResult) -> bool:
    """ReDoS 闸门与记录：返回 True 表示本规则应跳过（危险 pattern）"""
    pattern_str = rule.get("pattern", "")
    # ReDoS 闸门: 规则文件在下游仓库中是 PR 可控面, 而本函数会拿其中的
    # 正则去匹配**任意长度的源码文件**。命中疑似灾难性回溯的 pattern 时
    # 跳过该规则并记 warning —— 不静默丢弃, 否则又是一次 fail-open。
    if is_dangerous(pattern_str):
        result.warnings.append(
            f"Rule '{rule.get('id', 'unknown')}': skipped, pattern is a suspected catastrophic-backtracking regex"
        )
        return True
    dangerous_excludes = [ep for ep in (rule.get("exclude_patterns") or []) if is_dangerous(ep)]
    if dangerous_excludes:
        result.warnings.append(
            f"Rule '{rule.get('id', 'unknown')}': "
            f"{len(dangerous_excludes)} exclude_pattern(s) skipped as "
            "suspected catastrophic-backtracking regex"
        )
    return False


def _is_rule_excluded(rule: dict[str, Any], p: Path, content: str) -> bool:
    """检查 exclude_files 与 exclude_patterns 是否命中"""
    # 检查 exclude_files
    if rule.get("exclude_files") and _should_exclude(p, rule["exclude_files"]):
        return True
    # 检查 exclude_patterns（基于内容排除）
    exclude_pats = rule.get("exclude_patterns", [])
    if exclude_pats:
        for ep in exclude_pats:
            if is_dangerous(ep):
                continue
            try:
                if re.search(ep, content):
                    return True
            except re.error:
                continue
    return False


def _apply_multiline(p: Path, rule: dict[str, Any], content: str, flags: int, result: ScanResult) -> None:
    for match in re.finditer(rule.get("pattern", ""), content, flags | re.MULTILINE):
        line_num = content[: match.start()].count("\n") + 1
        col = match.start() - content.rfind("\n", 0, match.start())
        result.issues.append(_make_issue(p, rule, line_num, max(0, col)))


def _apply_per_line(p: Path, rule: dict[str, Any], lines: list[str], flags: int, result: ScanResult) -> None:
    pattern_str = rule.get("pattern", "")
    for line_num, line in enumerate(lines, 1):
        stripped = line.strip()
        # 跳过注释行
        if stripped.startswith("#") or stripped.startswith("//"):
            continue
        for match in re.finditer(pattern_str, line, flags):
            result.issues.append(_make_issue(p, rule, line_num, match.start() + 1))


def _apply_rule(rule: dict[str, Any], p: Path, content: str, lines: list[str], result: ScanResult) -> None:
    pattern_str = rule.get("pattern", "")
    if not pattern_str or pattern_str == "None":
        return
    if _check_rule_gate(rule, result):
        return
    if _is_rule_excluded(rule, p, content):
        return
    try:
        flags = re.IGNORECASE if rule.get("ignore_case", False) else 0
        is_multiline = rule.get("multiline", False) or ("\n" in pattern_str)
        if is_multiline:
            _apply_multiline(p, rule, content, flags, result)
        else:
            _apply_per_line(p, rule, lines, flags, result)
    except re.error:
        return


def _dedup_missing_all(result: ScanResult) -> None:
    # Post-process: deduplicate py-missing-all (file-level check, report once)
    seen_missing_all = False
    deduped: list[ScanIssue] = []
    for issue in result.issues:
        if issue.rule_id == "py-missing-all":
            if seen_missing_all:
                continue
            seen_missing_all = True
        deduped.append(issue)
    result.issues = deduped


def scan_file(filepath: str | Path) -> ScanResult:
    """扫描单个文件，返回结果"""
    p = Path(filepath)
    result = ScanResult(file=str(p), language="unknown")

    if not p.exists():
        result.error = f"File not found: {p}"
        result.passed = False
        return result

    _sync_rule_paths()
    lang = _detect_language(p)
    if lang is None:
        result.language = "unknown"
        result.passed = True  # No rules = no issues
        return result
    result.language = lang

    # 加载规则
    rules = _load_rules_for_language(lang)
    if not rules:
        result.passed = True  # No rules for this language
        return result

    # 读取文件
    content = _read_file_content(p, result)
    if content is None:
        return result

    lines = content.split("\n")

    # 应用规则
    for rule in rules:
        _apply_rule(rule, p, content, lines, result)

    _dedup_missing_all(result)
    result.passed = len(result.issues) == 0
    return result


def scan_files(filepaths: list[str | Path]) -> list[ScanResult]:
    """批量扫描多个文件"""
    results: list[ScanResult] = []
    for fp in filepaths:
        results.append(scan_file(fp))
    return results


def print_results(results: list[ScanResult], verbose: bool = False) -> int:
    """打印扫描结果。返回 exit code (0=通过)"""
    total_issues = 0
    failed_files = 0

    for result in results:
        if result.error:
            print(f"❌ {result.file}: {result.error}")
            failed_files += 1
            continue
        if result.issues:
            has_errors = any(issue.severity == "error" for issue in result.issues)
            icon = "❌" if has_errors else "⚠️"
            print(f"{icon} {result.file} ({result.language}) — {len(result.issues)} issue(s)")
            for issue in result.issues:
                sev = issue.severity
                sev_icon = "🔴" if sev == "error" else ("🟡" if sev == "warning" else "ℹ️")
                print(f"   Line {issue.line}: {sev_icon} [{issue.category}] {issue.message}")
                if verbose and issue.fix_hint:
                    print(f"       💡 {issue.fix_hint}")
            total_issues += len(result.issues)
            if has_errors:
                failed_files += 1
        else:
            if verbose:
                print(f"✅ {result.file} ({result.language})")

    print(f"\nSummary: {len(results)} files, {failed_files} failed, {total_issues} issues")
    return 1 if failed_files > 0 else 0
