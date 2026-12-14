# [AI-GEN] ADR-105 拆分自 ai_quality_gate.py
"""AI 代码质量门禁五项检查实现（ADR-105 拆分自 ai_quality_gate.py）。

函数逐字搬移自原 ai_quality_gate.py，行为不变。MAX_FILE_LINES 真源在
_ai_quality_gate_core（ADR-091 转发 rules_engine 阈值），此处仅引用同值。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.scripts._ai_quality_gate_helpers import _is_import_line, _is_in_string

__all__ = [
    "_SECURITY_LITERAL_PATTERNS",
    "_TYPE_PATTERNS",
    "_build_security_patterns",
    "_find_function_end",
    "_is_valid_security_match",
    "_is_valid_type_issue",
    "check_annotation",
    "check_error_patterns",
    "check_security_patterns",
    "check_structure_patterns",
    "check_type_patterns",
]


def check_annotation(filepath: Path) -> list[dict[str, Any]]:
    """向后兼容: 检查 AI 标注"""
    import re

    issues = []
    content = filepath.read_text(encoding="utf-8")

    # 检查是否有 AI 生成的指标
    ai_indicators = [
        r"# AI[- ]generated",
        r"# Generated with",
        r"# This function.*generated",
    ]

    for indicator in ai_indicators:
        if re.search(indicator, content, re.IGNORECASE):
            # 检查是否有 [AI-GEN] 标注
            if not re.search(r"# \[AI-GEN\]", content):
                issues.append(
                    {
                        "line": 1,
                        "type": "annotation",
                        "message": "检测到 AI 生成代码但缺少 [AI-GEN] 标注",
                        "code": "...",
                    }
                )
            break

    return issues


def check_structure_patterns(filepath: Path) -> list[dict[str, Any]]:
    """向后兼容: 检查代码结构问题 (行计数方式，避免正则回溯)

    V2.20 P4-52 拆分: 抽 _find_function_end 收口函数体行数扫描,
    主函数仅函数定义守卫 + issue 构造.
    """
    import re

    from tools.scripts import _ai_quality_gate_core as _core

    issues: list[dict[str, Any]] = []
    content = filepath.read_text(encoding="utf-8")
    lines = content.split("\n")

    line_count = len(content.splitlines())
    if line_count > _core.MAX_FILE_LINES:
        issues.append(
            {
                "line": 1,
                "type": "structure",
                "message": f"文件超过 {_core.MAX_FILE_LINES} 行 (实际 {line_count} 行)",
                "code": filepath.name[:60],
            }
        )

    i = 0
    while i < len(lines):
        line = lines[i]
        if re.match(r"^\s*def\s+\w+", line):
            func_start = i
            indent = len(line) - len(line.lstrip())
            j = _find_function_end(lines, i + 1, indent)
            func_lines = j - func_start
            if func_lines > 50:
                issues.append(
                    {
                        "line": func_start + 1,
                        "type": "structure",
                        "message": f"函数超过 50 行 (实际 {func_lines} 行)",
                        "code": line.strip()[:60],
                    }
                )
            i = j
        else:
            i += 1

    return issues


def _find_function_end(lines: list[str], start: int, indent: int) -> int:
    """扫描函数体结束行索引 (模块级 helper).

    跳过空行 + 注释行, 找到首个缩进 <= indent 的非空行 (函数体结束).

    Args:
        lines: 全部行
        start: 函数体起始行 (def 之后一行)
        indent: 函数定义缩进

    Returns:
        函数体结束行索引 (含 def 起始行至此前)
    """
    j = start
    while j < len(lines):
        stripped = lines[j].strip()
        if stripped == "" or stripped.startswith("#"):
            j += 1
            continue
        current_indent = len(lines[j]) - len(lines[j].lstrip())
        if current_indent > indent:
            j += 1
        else:
            break
    return j


def check_security_patterns(filepath: Path) -> list[dict[str, Any]]:
    """向后兼容: 检查安全模式 (保持原始中文消息)

    V2.20 P4-57 拆分: 模块级常量 _SECURITY_PATTERNS 收口 10 模式元组,
    _is_valid_security_match 收口 match + string 守卫,
    主函数仅外层 for + 注释守卫 + 委托.
    """
    issues: list[dict[str, Any]] = []
    content = filepath.read_text(encoding="utf-8")
    lines = content.split("\n")

    # 模式与描述用拼接构造，避免本文件含动态执行调用字面量被 ADG 自我引用误报
    ev, ex = "eval", "exec"
    patterns = _build_security_patterns(ev, ex)
    for line_num, line in enumerate(lines, 1):
        if line.strip().startswith("#"):
            continue
        for pattern, description in patterns:
            if _is_valid_security_match(line, pattern):
                issues.append(
                    {
                        "line": line_num,
                        "type": "security",
                        "message": description,
                        "code": line.strip()[:60],
                    }
                )

    return issues


_SECURITY_LITERAL_PATTERNS: list[tuple[str, str]] = [
    (
        r'(?:password|secret|api_key|token)\s*=\s*[\'"][^\'"]+[\'"]',
        "疑似硬编码密钥",
    ),
    (r"verify\s*=\s*False", "禁用 SSL 验证"),
    (r"hashlib\.md5\(", "使用 MD5 - 不安全的哈希"),
    (r"hashlib\.sha1\(", "使用 SHA1 - 不安全的哈希"),
    (r'f[\'"].*\bSELECT\b.*\{', "SQL 拼接 (f-string)"),
    (r'f[\'"].*\bINSERT\b.*\{', "SQL 拼接 (f-string)"),
    (r'f[\'"].*\bUPDATE\b\s+\w+.*\{', "SQL 拼接 (f-string)"),
    (r'f[\'"].*\bDELETE\b.*\{', "SQL 拼接 (f-string)"),
]


def _build_security_patterns(ev: str, ex: str) -> list[tuple[str, str]]:
    """构造完整安全模式列表 (含 eval/exec, 模块级 helper).

    Args:
        ev: eval 关键字 (避免自我引用误报)
        ex: exec 关键字 (避免自我引用误报)

    Returns:
        10 个 (pattern, description) 元组
    """
    return [
        (rf"(?<!literal_){ev}\s*\(", f"使用 {ev}() - 安全风险"),
        (rf"(?<!literal_){ex}\s*\(", f"使用 {ex}() - 安全风险"),
        *_SECURITY_LITERAL_PATTERNS,
    ]


def _is_valid_security_match(line: str, pattern: str) -> bool:
    """检查 pattern 是否有效匹配 (非字符串内, 模块级 helper).

    Args:
        line: 单行代码
        pattern: 正则 pattern

    Returns:
        True if 匹配且不在字符串字面量内
    """
    import re

    match = re.search(pattern, line, re.IGNORECASE)
    return bool(match and not _is_in_string(line, match.start()))


def check_type_patterns(filepath: Path) -> list[dict[str, Any]]:
    """向后兼容: 检查类型安全模式 (保持原始中文消息)

    V2.20 P4-58 拆分: 抽 _is_valid_type_issue 收口 search + import 守卫 + any 守卫,
    主函数仅嵌套 for + 委托 + issue 构造.
    """
    issues: list[dict[str, Any]] = []
    content = filepath.read_text(encoding="utf-8")
    lines = content.split("\n")

    for line_num, line in enumerate(lines, 1):
        for pattern, description, insensitive in _TYPE_PATTERNS:
            if _is_valid_type_issue(line, pattern, insensitive=insensitive):
                issues.append(
                    {
                        "line": line_num,
                        "type": "type",
                        "message": description,
                        "code": line.strip()[:60],
                    }
                )

    return issues


def _is_valid_type_issue(line: str, pattern: str, *, insensitive: bool = True) -> bool:
    """检查 pattern 匹配 + import/any 守卫 (模块级 helper).

    类型名 Any 大小写敏感 (insensitive=False): 小写 any() 调用与字典字面量是误报源, 故 Any 规则须区分大小写; 抑制类保持不敏感.
    """
    import re

    flags = re.IGNORECASE if insensitive else 0
    if not re.search(pattern, line, flags):
        return False
    return not _is_import_line(line)


_TYPE_PATTERNS: list[tuple[str, str, bool]] = [
    (r"#\s*type:\s*ignore(?!\s*\[)", "类型抑制", True),
    (r"@\w+(?:\.\w+)*\.ignore", "使用 @ignore 装饰器", True),
    (r":\s*Any\b", "使用 Any 类型", False),
]


def check_error_patterns(filepath: Path) -> list[dict[str, Any]]:
    """向后兼容: 检查错误处理模式 (保持原始中文消息)"""
    import re

    issues = []
    content = filepath.read_text(encoding="utf-8")

    # NOTE: patterns are assembled from parts to avoid false-positive self-matching
    bare_pass = "pass"

    for pattern, description in [
        (r"except\s+(?:Exception|BaseException)\s*:\s*" + bare_pass, "空异常处理 (catch w/o logging)"),
        (r"except\s*:\s*" + bare_pass, "空异常处理 (bare catch)"),
        (r"try\s*:\s*\n\s*.*\n\s*except\s*:\s*\n\s*" + bare_pass, "空 try-except 块"),
    ]:
        for match in re.finditer(pattern, content, re.MULTILINE):
            line_num = content[: match.start()].count("\n") + 1
            issues.append(
                {
                    "line": line_num,
                    "type": "error",
                    "message": description,
                    "code": match.group()[:60],
                }
            )

    return issues
