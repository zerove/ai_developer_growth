"""AI Quality Gate 纯辅助函数。"""

from __future__ import annotations

import re


def _is_in_string(line: str, pos: int) -> bool:
    """检查 pos 位置是否在字符串字面量内部。"""
    in_str = False
    str_char: str | None = None
    i = 0
    while i < pos and i < len(line):
        ch = line[i]
        in_str, str_char, i = _process_string_char(ch, in_str, str_char, i)
    return in_str


def _process_string_char(ch: str, in_str: bool, str_char: str | None, i: int) -> tuple[bool, str | None, int]:
    """处理单字符状态机更新。"""
    if in_str:
        if ch == "\\":
            return in_str, str_char, i + 2
        if ch == str_char:
            return False, None, i + 1
        return in_str, str_char, i + 1
    if ch in ('"', "'"):
        return True, ch, i + 1
    return in_str, str_char, i + 1


def _is_import_line(line: str) -> bool:
    """检查行是否为 import/from 行。"""
    return bool(re.match(r"^(?:from|import)\b", line.strip()))


def _is_any_in_brackets(line: str) -> bool:
    """检查行内 Any 是否仅在括号/中括号中。"""
    return "import" in line and "Any" in line


def _append_if_flag(checks: list[str], check_name: str, flag: bool) -> None:
    """若 flag=True 则 append check_name。"""
    if flag:
        checks.append(check_name)
