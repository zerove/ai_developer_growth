"""治理审计的不安全模式表 (ADR-090 自 governance_auditor 拆出, 结构限额)。"""

from __future__ import annotations

from typing import NamedTuple


class UnsafePattern(NamedTuple):
    """不安全模式定义: 正则, 描述, 排除文件列表, 排除正则"""

    pattern: str
    desc: str
    exclude_files: list[str]
    exclude_pattern: str | None = None


UNSAFE_PATTERNS: list[UnsafePattern] = [
    UnsafePattern(
        pattern=r"eval\(",
        desc="eval 调用 - 代码注入风险",
        exclude_files=[
            "auto_fix.py",
            "generate_fixes.py",
            "ai_quality_gate.py",
            "rule_editor.py",
            "hallucination_detector.py",
            "_hallucination_patterns.py",
            "fix_heuristics.py",
        ],
    ),
    UnsafePattern(
        pattern=r"exec\(",
        desc="exec 调用 - 代码注入风险",
        exclude_files=[
            "auto_fix.py",
            "generate_fixes.py",
            "ai_quality_gate.py",
            "rule_editor.py",
            "hallucination_detector.py",
            "_hallucination_patterns.py",
            "fix_heuristics.py",
        ],
    ),
    UnsafePattern(
        pattern=r"os\.system\(",
        desc="系统命令直调 - 应使用 subprocess",
        exclude_files=[
            "generate_fixes.py",
            "hallucination_detector.py",
            "_hallucination_patterns.py",
            "fix_heuristics.py",
            "auto_fix.py",
        ],
    ),
    UnsafePattern(
        pattern=r"pickle\.loads?\(",
        desc="pickle - 反序列化风险",
        exclude_files=["generate_fixes.py", "hallucination_detector.py"],
    ),
    UnsafePattern(
        pattern=r"yaml\.load\((?!.*Loader)",
        desc="yaml.load 不安全 - 应使用 safe_load",
        # 早前这里同时设了 exclude_pattern=r"yaml\.load\((?!.*Loader)"，与 pattern
        # 完全相同。_check_unsafe_patterns 先判 exclude 再判 pattern，两者相同
        # 导致排除永远先命中并 continue —— 这条规则从此永不触发（死规则），
        # 恰好掩盖了它本该检出的不安全反序列化。改为只靠 exclude_files 排除
        # 规则定义文件里描述该模式的字符串字面量。
        exclude_files=["generate_fixes.py", "hallucination_detector.py", "_hallucination_patterns.py", "auto_fix.py"],
    ),
]
