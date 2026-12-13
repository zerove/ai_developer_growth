"""AST 修复策略混入（拆分自 ast_fixer 门面，方法体逐字搬移）。

承载 ASTFixer 的五个修复策略方法与 __init__，方法体逐字搬移自原
ast_fixer.py（类内缩进与方法体零改动）。策略方法仅调用 FixResult 构造与 re 文本匹配，不跨域
互调其他 ASTFixer 方法，故无门面解析点；组合类 ASTFixer 在门面由
本混入与 _ast_fixer_core._FixCoreMixin 多重继承组成。
"""

from __future__ import annotations

import re
from pathlib import Path

from tools.scripts.rules_engine.ast_parser import ASTParser, FileAST, get_parser

from ._ast_fixer_empty import _scan_empty_functions
from ._ast_fixer_models import FixResult
from ._ast_fixer_unused import _find_unused_assignments


class _FixStrategiesMixin:
    """修复策略域混入：__init__ 与五个 _fix_* 策略方法（逐字搬移）。"""

    def __init__(self) -> None:
        self.parser: ASTParser = get_parser()

    def _fix_bare_except(self, content: str, ast_result: FileAST, filepath: Path) -> list[FixResult]:
        """Fix bare except clauses by replacing with except Exception."""
        fixes: list[FixResult] = []
        lines = content.splitlines()

        for i, line in enumerate(lines, 1):
            match = re.match(r"^(\s*)except\s*:\s*$", line)
            if match:
                indent = match.group(1)
                original = line.rstrip()
                replacement = f"{indent}except Exception:"
                fixes.append(
                    FixResult(
                        rule_id="fix-bare-except",
                        description="Replace bare except with except Exception",
                        file=str(filepath),
                        line=i,
                        column=0,
                        original=original,
                        replacement=replacement,
                        confidence=0.95,
                        auto_safe=True,
                    )
                )

        return fixes

    def _fix_bare_except_pass(self, content: str, filepath: Path) -> list[FixResult]:
        """Fix bare except+pass by adding a comment."""
        fixes: list[FixResult] = []
        lines = content.splitlines()

        for i, line in enumerate(lines, 1):
            if re.match(r"^\s*except.*:\s*$", line) and i < len(lines):
                next_line = lines[i].strip() if i < len(lines) else ""
                if next_line == "pass":
                    fixes.append(
                        FixResult(
                            rule_id="fix-empty-except",
                            description="Flag silenced exception with a TODO comment",
                            file=str(filepath),
                            line=i + 1,
                            column=0,
                            original="pass",
                            replacement="pass  # TODO: Handle this exception",
                            confidence=0.8,
                            # ADR-067: 原为 auto_safe=True, 但本规则插入的是
                            # # TODO 注释而非真正处理异常 —— 它标记问题而非修复
                            # 问题, 降低代码质量。ADR-066 让 fix_file 真正写盘
                            # 后, 实测 --path tools/scripts --dry-run 有 204 处
                            # auto-safe 修复且抽样全为本规则, 批量注入会污染代码库。
                            # 对比 fix-bare-except (except: -> except Exception:)
                            # 是真正的语义安全改写。二者同标 auto_safe 混淆了
                            # "语法安全"与"质量有益"。降级后仍会被报告, 需人工决定。
                            auto_safe=False,
                        )
                    )

        return fixes

    def _fix_unused_variables(self, content: str, ast_result: FileAST, filepath: Path) -> list[FixResult]:
        """Fix unused variables by prefixing with underscore."""
        fixes: list[FixResult] = []
        lines = content.splitlines()
        for i, indent, var_name in _find_unused_assignments(content, lines):
            fixes.append(
                FixResult(
                    rule_id="fix-unused-var",
                    description=f"Prefix unused variable '{var_name}' with underscore",
                    file=str(filepath),
                    line=i,
                    column=len(indent),
                    original=var_name,
                    replacement=f"_{var_name}",
                    confidence=0.7,
                    auto_safe=False,  # Requires review
                )
            )
        return fixes

    def _fix_empty_functions(self, content: str, ast_result: FileAST, filepath: Path) -> list[FixResult]:
        """Add 'pass' to functions whose body is genuinely absent.

        ADR-069: 原实现只看 def 的**下一行**是否为空, 从不检查 def 行
        自身是否已带 ``: ...`` 这类同行体。实测 ``def f(self) -> bool: ...``
        被判定为"空函数", 修复后变成::

            def f(self) -> bool: ...
                pass

        该文件**无法再被解析** (IndentationError), 而 CLI 同时打印
        ``✅ Fixes applied: 1/1`` —— "报告成功却破坏代码"。

        ``body_lines <= 1`` 涵盖两种本质不同的情形:
        - 体与 def 同行 (``...`` 等): **已有体**, 不可插入
        - 体在下一行且内容为空: **确实无体**, 需要插入

        判据用 ``end_line``: 同行体时 AST 的 ``end_lineno`` 等于
        ``lineno``; 体确实缺失时 ``end_lineno`` 更大（指向空行）。
        这比按文本找冒号可靠 —— ``def f(self, x: int = 3):`` 的
        首个冒号属于参数注解, 文本猜测极易出错。

        实测可达性: Python 不允许空函数体, 因此"确实无体"的输入
        在解析阶段就会失败、根本进不到本规则。基线态全仓扫描
        ``tools/scripts`` 的 209 个文件, ``fix-empty-function``
        **仅有 2 处触发, 且两处都是同行 ``...`` 体** —— 也就是说
        本规则在真实代码库里的唯一实际效果就是**破坏合法代码**。
        修复后触发数归 0, 这是预期结果而非回归。若将来出现真正
        的空体 (如解析器缺陷或非 Python 语言支持), 本规则需重新验证。
        """
        return _scan_empty_functions(content, ast_result, filepath)

    def _fix_long_functions(self, content: str, ast_result: FileAST, filepath: Path) -> list[FixResult]:
        """Suggest refactoring for long functions (non-auto)."""
        fixes: list[FixResult] = []

        for func in ast_result.functions:
            if func.body_lines > 50:
                fixes.append(
                    FixResult(
                        rule_id="suggest-refactor",
                        description=f"Function '{func.name}' is {func.body_lines} lines - consider refactoring",
                        file=str(filepath),
                        line=func.line,
                        column=0,
                        original=func.name,
                        replacement="",
                        confidence=0.6,
                        auto_safe=False,
                    )
                )

        return fixes


__all__ = ["_FixStrategiesMixin"]
