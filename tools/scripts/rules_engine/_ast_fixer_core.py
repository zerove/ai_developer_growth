"""AST 修复核心流程混入（拆分自 ast_fixer 门面，方法体逐字搬移）。

承载 ASTFixer 的 fix_file / fix_content / _verify_syntax / _apply_fix /
format_fix_report，方法体逐字搬移自原 ast_fixer.py（类内缩进不变；
仅跨域调用点改经门面解析，见下）；内部同域调用
（_apply_fix、_verify_syntax）保持 self 直调，跨策略域调用（五个
_fix_* 方法）一律经 _ast_fixer_resolver._resolve_method 按名从门面
ASTFixer 解析为绑定方法，使测试对门面类属性的 patch（实测
_fix_empty_functions）经门面到达真实调用路径。

TYPE_CHECKING 存根仅在类型层声明 ASTFixer 组合类供存根引用，运行
时不导入门面（避免循环导入），且不参与任何运行期调用。
"""

from __future__ import annotations

import ast as python_ast
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tools.scripts.rules_engine.ast_parser import ASTParser as ASTParser
from tools.scripts.rules_engine.ast_parser import FileAST

from ._ast_fixer_models import FixReport, FixResult
from ._ast_fixer_resolver import _resolve_method

if TYPE_CHECKING:
    from .ast_fixer import ASTFixer as ASTFixer


class _FixCoreMixin:
    """核心修复流程域混入：fix_file 等五方法（逐字搬移，跨域调用经门面解析）。"""

    parser: ASTParser  # 类型层声明：实例由策略域 __init__ 注入 get_parser() 结果

    def fix_file(
        self,
        filepath: Path,
        rules: dict[str, Any] | None = None,
        dry_run: bool = False,
    ) -> FixReport | None:
        """Apply AST-based fixes to a file.

        Args:
            filepath: Path to the file to fix.
            rules: Rules configuration.
            dry_run: If True, only report what would be fixed.

        Returns:
            FixReport with all fixes, or None if parsing fails.
        """
        try:
            content = filepath.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None

        language = self.parser._detect_language(filepath)
        tree = self.parser.parse(content, language)
        if tree is None:
            return None

        ast_result = self.parser.parse_file(filepath, language)
        if ast_result is None:
            return None

        start = time.monotonic()
        fixes: list[FixResult] = []

        # Apply various fix strategies
        fixes.extend(_resolve_method(self, "_fix_unused_variables")(content, ast_result, filepath))
        fixes.extend(_resolve_method(self, "_fix_bare_except")(content, ast_result, filepath))
        fixes.extend(_resolve_method(self, "_fix_bare_except_pass")(content, filepath))
        fixes.extend(_resolve_method(self, "_fix_empty_functions")(content, ast_result, filepath))
        fixes.extend(_resolve_method(self, "_fix_long_functions")(content, ast_result, filepath))

        # Sort fixes by position (reverse order for safe replacement)
        fixes.sort(key=lambda f: (f.line, f.column), reverse=True)

        # Apply fixes
        fixed_content = content
        applied_count = 0
        if not dry_run:
            for fix in fixes:
                if fix.auto_safe:
                    new_content = self._apply_fix(fixed_content, fix)
                    if new_content != fixed_content:
                        applied_count += 1
                    fixed_content = new_content

        # ADR-066: 必须把 fixed_content 写回文件。原实现只算出 fixed_content
        # 却从不落盘, CLI 仍打印 "✅ Fixes applied" 且 exit=total_fixes,
        # 用户以为代码已改而实际未改 —— 属"声称已修复"的假成功。
        # 仅在内容实际变化时写入, 避免无谓的 mtime 变动。
        #
        # ADR-070: 写盘前必须做语法自检。ADR-069 实测证明逐条规则修补
        # 会漏 —— 本规则的守卫能挡住它, 但这依赖"守卫覆盖了所有产生
        # 非法代码的路径"这一假设, 而该假设在 tree-sitter 静默接受非法
        # Python 时无法验证。故在写盘这一层加一道与规则无关的兜底:
        # 修复结果只要无法解析, 就整体回退、不写一个字节。
        syntax_violation: bool | None = None
        syntax_error: str | None = None
        if not dry_run and fixed_content != content:
            checked, violation, error = self._verify_syntax(fixed_content, language)
            # 三态: True=跑了且失败 / False=跑了且通过 / None=跑不了
            # (校验器不可用)。`checked` 与 `violation` 必须分开返回 ——
            # 只靠 `violation is False` 无法区分"已验证安全"与"不知道"。
            syntax_violation = True if violation else (False if checked else None)
            syntax_error = error
            if violation:
                # 拒绝写盘: 报告仍如实返回发现的修复数, 但 applied_fixes
                # 必须归 0 —— 否则又是"报告成功、磁盘未改"的假绿灯。
                fixed_content = content
                applied_count = 0
                syntax_violation = True
                syntax_error = error
        if not dry_run and fixed_content != content:
            try:
                filepath.write_text(fixed_content, encoding="utf-8")
            except OSError:
                # 写回失败必须让调用方知道, 不能静默返回"已修复"报告。
                return None

        fix_time = (time.monotonic() - start) * 1000

        return FixReport(
            file=str(filepath),
            fixes=fixes,
            original_content=content,
            fixed_content=fixed_content,
            fix_time_ms=fix_time,
            total_fixes=len(fixes),
            auto_safe_fixes=sum(1 for f in fixes if f.auto_safe),
            applied_fixes=applied_count,
            syntax_violation=syntax_violation,
            syntax_error=syntax_error,
        )

    def _verify_syntax(self, content: str, language: str) -> tuple[bool, bool, str | None]:
        """校验修复后的内容是否仍可解析 (ADR-070 写盘兜底).

        Returns:
            ``(checked, violation, error)``:
            - ``checked``: 校验器是否可用并真的跑了。
            - ``violation``: 自检跑了且**失败**。
            - ``error``: 失败原因, 供 CLI 透出。

            ``checked=False`` 表示**无法判断**(语言不支持 / 解析器缺失)。
            此时不得谎报"检查通过", 调用方据此把
            ``FixReport.syntax_violation`` 记为 ``None`` 而非 ``False``。

        Python 走 ``ast.parse``, 其余语言走 tree-sitter 的
        ``root_node.has_error``。

        两条路径的灵敏度差异是实测结论, 不能想当然 (ADR-070):
        ``ast.parse`` 拒绝 ``def f(): ...`` 后跟一行多缩进的 ``pass``
        (IndentationError), 而 tree-sitter 对同一份代码
        ``has_error=False`` —— 它**看不见** ADR-069 那类破坏。
        因此 Python 必须用 ``ast.parse``, 用 tree-sitter 检查
        Python 等于没检查。
        """
        if language == "python":
            try:
                python_ast.parse(content)
            except SyntaxError as exc:
                return True, True, f"{type(exc).__name__}: {exc}"
            return True, False, None

        tree = self.parser.parse(content, language)
        if tree is None:
            return False, False, None
        if tree.root_node.has_error:
            return True, True, "tree-sitter reported a syntax error"
        return True, False, None

    def fix_content(
        self,
        content: str,
        language: str,
        rules: dict[str, Any] | None = None,
    ) -> tuple[str, list[FixResult]]:
        """Apply fixes to code content directly.

        Returns:
            Tuple of (fixed_content, list_of_fixes).
        """
        tree = self.parser.parse(content, language)
        if tree is None:
            return content, []

        # Create a temporary FileAST for analysis
        ast_result = FileAST(
            language=language,
            functions=[],
            classes=[],
            imports=[],
            global_variables=[],
            error_nodes=[],
            total_nodes=0,
            parse_time_ms=0,
        )

        fixes: list[FixResult] = []
        fixes.extend(_resolve_method(self, "_fix_bare_except")(content, ast_result, Path("<string>")))
        fixes.extend(_resolve_method(self, "_fix_bare_except_pass")(content, Path("<string>")))

        fixes.sort(key=lambda f: (f.line, f.column), reverse=True)

        fixed = content
        for fix in fixes:
            if fix.auto_safe:
                fixed = self._apply_fix(fixed, fix)

        return fixed, fixes

    def _apply_fix(self, content: str, fix: FixResult) -> str:
        """Apply a single fix to content."""
        lines = content.splitlines(keepends=True)

        if fix.line < 1 or fix.line > len(lines):
            return content

        line_idx = fix.line - 1
        line = lines[line_idx]

        if fix.original and fix.original in line:
            lines[line_idx] = line.replace(fix.original, fix.replacement, 1)
        elif fix.replacement and not fix.original:
            # Insert new line
            lines.insert(line_idx, fix.replacement + "\n")
        else:
            # Replace entire line
            lines[line_idx] = fix.replacement + "\n"

        return "".join(lines)

    def format_fix_report(self, report: FixReport) -> str:
        """Format a fix report as human-readable text."""
        if not report.fixes:
            return f"No fixes found in {report.file}"

        lines = [
            f"Fix Report: {report.file}",
            "=" * 60,
            f"Total fixes: {report.total_fixes} ({report.auto_safe_fixes} auto-safe)",
            f"Analysis time: {report.fix_time_ms:.1f}ms",
            "",
        ]

        for fix in report.fixes:
            status = "AUTO" if fix.auto_safe else "REVIEW"
            lines.append(f"[{status}] {fix.rule_id} (line {fix.line})")
            lines.append(f"  {fix.description}")
            if fix.original:
                lines.append(f"  - {fix.original}")
            lines.append(f"  + {fix.replacement}")
            lines.append(f"  Confidence: {fix.confidence:.0%}")
            lines.append("")

        return "\n".join(lines)


__all__ = ["_FixCoreMixin"]
