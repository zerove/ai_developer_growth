"""AI 标注检查输出。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from ._check_ai_annotation_constants import (
    _AI_GENERATED_INDICATORS,
    _STRICT_SCAN_HEADER_LINES,
    AI_ASSISTED_PATTERN,
    AI_GENERATED_PATTERN,
    AI_REVIEWED_PATTERN,
)


def _build_missing_annotation_issue(filepath: Path) -> dict[str, Any]:
    """构造"核心脚本缺少 AI 标注"建议项.

    V2.19 P3-18 拆分: 从 check_strict_mode (B=9) 抽出.
    """
    return {
        "file": str(filepath),
        "issue": "核心脚本建议添加 AI 标注 (# ai-generated/ai-assisted/ai-reviewed)",
        "severity": "info",
    }


def _print_issues(result: dict[str, Any]) -> None:
    """打印 check_file 返回的 issues.

    V2.19 P3-19 拆分: 从 _process_file (B=9) 抽出.
    """
    for issue in result["issues"]:
        print(f"   {issue}")


def _decide_status(
    passed: bool,
    has_annotation: bool,
    strict: bool,
    fix_applied: int,
) -> tuple[str, int]:
    """根据 passed / has_annotation / strict 决定 status.

    V2.19 P3-49 拆分: 从 _process_file (B=6) 抽出.
    规则: pass / warn (strict+无标注) / fail.
    """
    if passed and not (strict and not has_annotation):
        return ("pass", fix_applied)
    if passed:
        return ("warn", fix_applied)
    return ("fail", fix_applied)


def _print_summary(passed: int, warned: int, failed: int) -> None:
    """Print summary and exit."""
    print("\n" + "=" * 60)
    print(f"  结果: {passed} 通过, {warned} 警告, {failed} 失败")
    print("=" * 60)
    sys.exit(1 if failed > 0 else 0)


def _read_file_or_error(filepath: Path) -> dict[str, Any] | str:
    """读取文件, 失败时返回失败 dict, 成功时返回内容字符串.

    V2.19 P3-21 拆分: 从 check_file (B=7) 抽出.
    """
    try:
        return filepath.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"passed": False, "issues": ["文件不存在"], "has_annotation": False}
    except OSError as e:
        return {"passed": False, "issues": [f"读取失败: {e}"], "has_annotation": False}


def _content_has_ai_marker(content: str) -> bool:
    """检查内容是否包含 AI 生成标记 (复用 _AI_GENERATED_INDICATORS).

    V2.19 P3-21 拆分: 从 check_file (B=7) 抽出.
    复用 _line_has_ai_indicator 的判定.
    """
    return any(p.search(content) for p in _AI_GENERATED_INDICATORS)


def _has_strict_annotation(lines: list[str]) -> bool:
    """扫描文件头部 30 行, 检查是否有 AI 标注 (任一 pattern).

    V2.19 P3-18 拆分: 从 check_strict_mode (B=9) 抽出.
    """
    for line in lines[:_STRICT_SCAN_HEADER_LINES]:
        if AI_GENERATED_PATTERN.match(line) or AI_ASSISTED_PATTERN.match(line) or AI_REVIEWED_PATTERN.match(line):
            return True
    return False


# [AI-GEN]
