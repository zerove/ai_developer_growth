"""rules_engine.auto_fix 的语法校验辅助。"""

from __future__ import annotations


def _verify_syntax(content: str, language: str | None) -> tuple[bool, bool, str | None]:
    """校验修复结果是否仍可解析 (ADR-072).

    直接复用 ``ASTFixer._verify_syntax`` —— 本模块与
    ``ast_fixer`` 是两条独立的写盘路径, 但"修复结果能否解析"这个
    判据完全相同, 没有理由各写一份(各写一份就意味着将来会各自漂移)。

    实测依据 (真实 CLI): ``py-os-system`` 正则遇到嵌套括号时会截断
    捕获组，导致自动修复产出语法错误但 CLI 仍报告成功并退出 0。
    ``language-rules --fix`` 会把无法解析的文件留在磁盘上 —— 比
    ADR-070 那处更糟, 因为它的汇总明确声称修复成功。

    Returns:
        ``(checked, violation, error)``, 语义同 ADR-070。
    """
    from .ast_fixer import ASTFixer

    lang = language if language else "python"
    return ASTFixer()._verify_syntax(content, lang)
