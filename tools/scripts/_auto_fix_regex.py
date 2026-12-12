"""正则修复提供者（auto_fix 拆分真源，见 ADR-100）。

`guard_pattern` 经本模块 `_resolve_guard` 解析后在各调用点标准形态执行（门面属性优先，支持测试 monkeypatch），见 ADR-100。
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tools.scripts.rules_engine import regex_cache
from tools.scripts.rules_engine.models import Issue

from ._auto_fix_models import FixAction, FixSafetyLevel
from ._auto_fix_provider_base import FixProvider

logger = logging.getLogger(__name__)


def _resolve_guard() -> Callable[[str, str], bool]:
    """解析当前守卫 callable（ADR-100）：门面属性优先，否则直查 regex_cache。

    调用点须以标准形态 ``guard_pattern(pattern, context)`` 执行守卫（静态清单按
    AST 调用名机械计数，见 tests/test_redos_structural_coverage.py）；别名助手曾使
    AST 计数归零，远程 CI run 48961373021 实测被结构测试拦截。后备解析经 ``getattr``
    返回 ``Any``，避开当前 mypy 对门面模块 ``__getattr__`` 跨模块 Callable 访问的 known
    issue，运行期行为不变。
    """
    import tools.scripts.auto_fix as _facade

    return getattr(_facade, "guard_pattern", regex_cache.guard_pattern)


class RegexFixProvider(FixProvider):
    """基于 fix_replacement 正则的通用修复提供者"""

    def __init__(
        self,
        name: str,
        safety_level: FixSafetyLevel = FixSafetyLevel.SAFE,
        rules: dict[str, dict[str, Any]] | None = None,
    ):
        super().__init__(name, safety_level)
        # FIX_RULES: rule_id -> {pattern, replacement, language}
        # P1-2 重构: 支持批量文件级 re.subn
        self.rules: dict[str, dict[str, Any]] = rules or {}

    # ── I-01 契约收敛 ─────────────────────────────────────────
    #
    # 历史行为把 ``issue.rule_id`` 当正则用 —— rule_id 是**标识符**而非 pattern,
    # 于是"检测用的正则"与"修复用的正则"根本不是一回事, 修复可能落到行内
    # 与问题无关的位置 (旧实现还会把整行所有匹配一并改写)。
    #
    # 收敛后的契约:
    #   1. pattern 优先取注册规则自身的 pattern (与文件级 apply_rules 同源);
    #   2. 规则 pattern 按 ``issue.column`` 精确锚定到上报的那一处命中;
    #   3. 只替换这一处匹配 —— 不再对整行所有匹配做替换;
    #   4. 零长匹配不替换 (替换空区间等于在行首凭空插入内容)。
    #
    # 向后兼容: 未注册该 rule_id 时回退到"rule_id 当 pattern"的历史行为,
    # 且回退路径不做列锚定 (rule_id 与上报列之间没有可验证的对应关系)。

    def _resolve_pattern(self, rule_id: str) -> tuple[str, bool]:
        """解析定位待修复片段所用的正则 pattern。

        Returns:
            (pattern, 是否来自注册规则)。来自注册规则时 pattern 是规则检测
            所用的那个正则, 可与 issue.column 对齐; 否则为历史回退路径。
        """
        info = self.rules.get(rule_id)
        if isinstance(info, dict):
            pattern = info.get("pattern")
            if isinstance(pattern, str) and pattern:
                return pattern, True
        return rule_id.replace(":", r"\:"), False

    @staticmethod
    def _select_match(compiled: re.Pattern[str], line: str, column: int) -> re.Match[str] | None:
        """选出待替换的匹配。

        - ``column > 0``（规则检测给出的 1-based 命中列）→ 只接受恰好命中该列
          的匹配, 保证"替换的就是上报的那一处"; 找不到则放弃修复。
        - ``column <= 0``（列信息不可用）→ 取第一个匹配。
        - 零长匹配一律跳过: 替换空区间等于凭空插入内容。
        """
        if column > 0:
            for candidate in compiled.finditer(line):
                if candidate.start() + 1 == column and candidate.end() > candidate.start():
                    return candidate
            return None
        first = compiled.search(line)
        if first is None or first.end() == first.start():
            return None
        return first

    def _resolve_match(self, issue: Issue, line: str) -> re.Match[str] | None:
        """解析 pattern 并选出待替换的匹配; pattern 不可信或无效时返回 None。"""
        pattern, from_rule = self._resolve_pattern(issue.rule_id)

        # pattern 与 fix_replacement 均来自规则配置 (PR 场景由外部贡献者控制),
        # 而 line 是被修复的源码行 —— 三者都不可信。且此处结果会**写回文件**,
        # 挂死代价高于只读检查。
        context = f"auto_fix/rule_pattern#{issue.rule_id}" if from_rule else "auto_fix/rule_id"
        guard_pattern = _resolve_guard()
        if guard_pattern(pattern, context):
            return None
        try:
            compiled = re.compile(pattern)
        except re.error:
            logger.warning(f"Regex fix failed for {issue.rule_id}: invalid regex pattern")
            return None
        return self._select_match(compiled, line, issue.column if from_rule else 0)

    def _build_action(self, issue: Issue, file_path: str, original_line: str, fixed_line: str) -> FixAction:
        """构造本次修复对应的 FixAction。"""
        return FixAction(
            rule_id=issue.rule_id,
            file=file_path,
            line=issue.line,
            column=issue.column,
            original=original_line.rstrip("\n\r"),
            replacement=fixed_line.rstrip("\n\r"),
            safety_level=self.safety_level,
            description=issue.fix_hint or f"Auto-fix for {issue.rule_id}",
            confidence=0.8,
        )

    def generate_fixes(
        self,
        issue: Issue,
        file_path: str,
        config: dict[str, Any] | None = None,
    ) -> list[FixAction]:
        if not issue.fix_replacement:
            return []

        # 读取文件获取原始行内容
        try:
            full_path = Path(file_path)
            if not full_path.exists():
                return []

            lines = full_path.read_text().splitlines(keepends=True)
            if not (0 < issue.line <= len(lines)):
                return []
            original_line = lines[issue.line - 1]

            match = self._resolve_match(issue, original_line)
            if match is None:
                return []
            try:
                replacement_text = match.expand(issue.fix_replacement)
            except re.error:
                logger.warning(f"Regex fix failed for {issue.rule_id}: invalid replacement template")
                return []

            fixed_line = original_line[: match.start()] + replacement_text + original_line[match.end() :]
            if fixed_line == original_line:
                return []
            return [self._build_action(issue, file_path, original_line, fixed_line)]
        except (re.error, TypeError, ValueError, AttributeError) as e:  # noqa: BLE001 -- 正则修复模板边界：re.error 已内层处理，此为替换文本构造兜底
            logger.warning(f"Regex fix failed for {issue.rule_id}: {e}")

        return []

    def apply_rules(self, file_path: str) -> list[FixAction]:
        """P1-2 重构入口 (V2.21 P5-16 拆分: 抽 _apply_single_rule + _write_if_changed).

        对文件全文应用 self.rules 的 re.subn, 返回 FixAction 列表.
        """

        try:
            full_path = Path(file_path)
            if not full_path.exists():
                return []

            content = full_path.read_text(encoding="utf-8")
            actions, content = self._apply_all_rules(content, file_path)
            self._write_if_changed(full_path, content, bool(actions))
        except Exception as e:  # noqa: BLE001 - 单文件正则修复失败不能中断整批，交由调用方看空结果
            logger.warning(f"Regex apply_rules failed for {file_path}: {e}")
            return []
        return actions

    def _apply_all_rules(self, content: str, file_path: str) -> tuple[list[FixAction], str]:
        """遍历 self.rules, 对 content 应用每条 re.subn 规则.

        Args:
            content: 文件原始内容
            file_path: 文件路径 (FixAction 记录用)

        Returns:
            (actions, new_content) 元组
        """
        import re

        actions: list[FixAction] = []
        for rule_id, info in self.rules.items():
            pattern = info.get("pattern")
            replacement = info.get("replacement")
            if not pattern or replacement is None:
                continue
            guard_pattern = _resolve_guard()
            if guard_pattern(pattern, f"auto_fix/apply_rules/{rule_id}"):
                continue
            new_content, count = re.subn(pattern, replacement, content)
            if count > 0 and new_content != content:
                actions.append(
                    FixAction(
                        rule_id=rule_id,
                        file=file_path,
                        line=1,
                        column=1,
                        original=content[:120] + "..." if len(content) > 120 else content,
                        replacement=new_content[:120] + "..." if len(new_content) > 120 else new_content,
                        safety_level=self.safety_level,
                        description=f"Regex fix {rule_id} applied {count} times",
                        confidence=0.9,
                    )
                )
                content = new_content
        return actions, content

    def _write_if_changed(self, full_path: Path, content: str, changed: bool) -> None:
        """如果有 fix action, 写回文件 (模块级 helper).

        Args:
            full_path: 文件完整路径
            content: 替换后内容
            changed: 是否有变化 (actions 非空)
        """
        if changed:
            full_path.write_text(content, encoding="utf-8")
