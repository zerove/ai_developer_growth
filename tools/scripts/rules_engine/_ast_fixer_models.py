"""AST 修复结果数据模型（拆分自 ast_fixer 门面，逐字搬移）。

仅定义 FixResult 与 FixReport 两个数据容器类，类体逐字搬移自原
ast_fixer.py，不含任何逻辑。门面 ast_fixer 再导出二者并回写
__module__ 为门面模块名。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FixResult:
    """Result of applying a fix."""

    rule_id: str
    description: str
    file: str
    line: int
    column: int
    original: str
    replacement: str
    confidence: float  # 0.0 to 1.0
    auto_safe: bool  # Safe to apply without review


@dataclass
class FixReport:
    """Summary of all fixes applied to a file."""

    file: str
    fixes: list[FixResult]
    original_content: str
    fixed_content: str
    fix_time_ms: float
    total_fixes: int
    auto_safe_fixes: int
    # ADR-066: 实际改变了内容的修复数。与 total_fixes 区分开, 因为
    # total_fixes 统计的是"发现的可修复项", 不保证每一项都真正改动了文本
    # (例如 _apply_fix 因行号越界而原样返回 —— 该守卫**存在**, 但 Phase 45
    #  全仓 209 文件实测 0 次触发, 属未观测路径)。dry_run 时恒为 0。
    #  已实测的 applied < auto_safe 成因: ADR-067 的 report-only 规则,
    #  以及 ADR-070 的语法自检拒绝写盘。
    applied_fixes: int = 0
    # ADR-070: 修复后内容的语法自检结论, 三态:
    #   True  —— 自检跑了且**失败**, 已拒绝写盘
    #   False —— 自检跑了且通过 (Python 走 ast.parse, 其余走 tree-sitter)
    #   None  —— **自检没跑**(dry_run / 内容无变化 / 校验器不可用)
    # 三态而非两态是必要的: 若"通过"与"没检查"都记 False, 调用方
    # 无法区分"已验证安全"与"根本不知道", 兜底就成了不可观测的。
    syntax_violation: bool | None = None
    # 自检失败的原因 (例如 "IndentationError: ..."), 供 CLI 直接透出。
    syntax_error: str | None = None


__all__ = ["FixReport", "FixResult"]
