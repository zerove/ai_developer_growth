"""上下文同步工作流编排 (ADR-090 自 context_sync 拆出, 结构限额)。

仅存放 ContextSyncManager 编排类; 组件在 _context_components, 入口在主模块转发保留。
输出与命令执行经主模块属性解析, 保留 patch.object(cs, ...) 打桩语义。
"""

from __future__ import annotations

import os
from pathlib import Path

from tools.scripts.agents._context_components import (
    ArchitectureGuard,
    ContextConfig,
    ContextSlicer,
    ContextSynthesizer,
    GitAnalyzer,
    ParallelExecutor,
    SpecAuditor,
    SpecificationEvolution,
    TestRunner,
)


def _ga_module() -> object:
    """主模块 (转发公开面与补丁点真源): 打桩经此模块属性即时生效。"""
    from tools.scripts.agents import context_sync as _cs

    return _cs


def _out(*args: object) -> None:
    """输出: 经主模块 print 解析 (保留测试替换 cs.print 的捕获语义)。"""
    _ga_module().print(*args)  # type: ignore[attr-defined]


def _sec(title: str) -> None:
    """章节标题: 经主模块 print_section 解析 (保留打桩语义)。"""
    _ga_module().print_section(title)  # type: ignore[attr-defined]


def _chk(name: str, passed: bool, detail: str = "") -> None:
    """检查结果行: 经主模块 print_check 解析 (保留打桩语义)。"""
    _ga_module().print_check(name, passed, detail)  # type: ignore[attr-defined]


class ContextSyncManager:
    def __init__(self, config: ContextConfig | None = None) -> None:
        self.config = config or ContextConfig()
        self.analyzer = GitAnalyzer()
        self.slicer = ContextSlicer()
        self.guard = ArchitectureGuard()
        self.auditor = SpecAuditor(self.config)
        self.synthesizer = ContextSynthesizer()
        self.executor = ParallelExecutor(max_workers=self.config.executor_max_workers)
        self.tester = TestRunner(timeout=self.config.test_timeout)
        self.evolution = SpecificationEvolution()

    def sync_context(self, project_root: str = ".", *, check_only: bool = False) -> int:
        """同步上下文：分析 Git 变更 -> 更新 CONTEXT.md。

        Args:
            project_root: 项目根目录。
            check_only: 仅分析/校验，不改写 CONTEXT.md/ADR.md（提交钩子等无副作用场景）。

        Returns:
            退出码，0 表示成功。
        """
        _sec("上下文同步")
        root = Path(project_root).resolve()
        _chk(f"项目根目录: {root}", True)
        no_write = self._report_sync_mode(check_only)

        changed_files = self.analyzer.get_changed_files(cwd=root)
        _chk(f"变更文件数: {len(changed_files)}", True)
        for f in changed_files[:10]:
            _out(f"  - {f}")
        if len(changed_files) > 10:
            _out(f"  ... 共 {len(changed_files)} 个文件")

        diff = self.analyzer.get_diff(cwd=root)
        _chk(f"Diff 大小: {len(diff)} 字符", True)

        context_file = root / self.config.context_file
        current_context = context_file.read_text(encoding="utf-8") if context_file.exists() else ""
        updated_context = self.synthesizer.synthesize_context_update(
            diff, "Git 变更同步", current_context, max_update_entries=self.config.max_update_entries
        )

        if no_write:
            _chk(f"CONTEXT.md 将更新: {'是' if updated_context != current_context else '否'}（未写入）", True)
            adr_file = root / self.config.adr_file
            _chk(f"ADR.md 将创建初始文件: {'是' if not adr_file.exists() else '否'}（未写入）", True)
            return 0

        cleaned = "\n".join(line.rstrip() for line in updated_context.splitlines())
        context_file.write_text(cleaned if cleaned.endswith("\n") else cleaned + "\n", encoding="utf-8")
        _chk(f"已更新: {context_file}", True)
        self._sync_adr(root, diff)
        return 0

    @staticmethod
    def _report_sync_mode(check_only: bool) -> bool:
        """输出同步模式并返回是否禁止写入。CI/检查模式均不改写仓库文件。"""
        ci_mode = os.environ.get("CI", "").strip().lower() in {"1", "true", "yes"}
        if ci_mode:
            _chk("CI 模式: 跳过 CONTEXT.md/ADR.md 改写（同步由显式命令负责）", True)
        elif check_only:
            _chk("检查模式: 仅分析不同步，不改写 CONTEXT.md/ADR.md", True)
        return check_only or ci_mode

    def _sync_adr(self, root: Path, diff: str) -> None:
        adr_file = root / self.config.adr_file
        if not adr_file.exists():
            # 创建初始 ADR
            adr_content = """# 架构决策记录 (ADR)

## 格式
- 标题: ADR-XXX: 简短描述
- 状态: 接受/废弃/替代
- 背景: 决策背景
- 决策: 具体决策
- 后果: 正面/负面影响

---

"""
            adr_file.write_text(adr_content if adr_content.endswith("\n") else adr_content + "\n", encoding="utf-8")
            _chk(f"已创建初始 ADR: {adr_file}", True)

    def _report_validate(self, scope: str, name: str, passed: bool, failed: list[str]) -> None:
        _chk(f"{scope} - {name}", passed)
        if not passed:
            failed.append(f"{scope} - {name}")

    def _validate_one_file(self, scope: str, path: Path, checks_fn: object, failed: list[str]) -> None:
        if not path.exists():
            self._report_validate(scope, "存在", False, failed)
            return
        for name, passed in checks_fn(path.read_text(encoding="utf-8")):  # type: ignore[operator]
            self._report_validate(scope, name, bool(passed), failed)

    def validate_context(self, context_file: str, adr_file: str) -> int:
        """验证 CONTEXT.md 和 ADR.md 格式。

        返回非 0 表示校验失败。任一子检查失败都必须让整体失败 —— 此前失败只
        打印不返回，退出码恒为 0，使该校验在 hooks / CI 中形同虚设（fail-open）。
        """
        _sec("上下文验证")

        ctx_path = Path(context_file)
        adr_path = Path(adr_file)
        failed: list[str] = []

        def ctx_checks(content: str) -> list[tuple[str, bool]]:
            # 头部区 = 首个 '## 更新记录:' 之前的内容。ADR-061: 头部曾被滚动窗口
            # 静默吞噬，仅靠全文 substring 检查（"项目状态" in content）无法发现 ——
            # 被吞掉的恰好就是含这些词的段落。必须做位置校验而非存在性校验。
            header, entries_text = ContextSynthesizer._split_header_and_entries(content)
            # 有更新记录却没有头部 = CONTEXT.md 已退化为纯同步日志（ADR-061 事故形态）
            header_required = bool(entries_text.strip())
            return [
                ("包含项目状态", "项目状态" in header or "Project Status" in header),
                ("包含决策记录", "决策" in header or "Decision" in header),
                ("包含计划", "计划" in header or "Plan" in header),
                ("固定头部非空", len(header.strip()) > 0 or not header_required),
                ("以一级标题开头", header.lstrip().startswith("# ")),
                ("非空", len(content.strip()) > 100),
            ]

        def adr_checks(content: str) -> list[tuple[str, bool]]:
            return [
                ("包含 ADR 标题", "ADR" in content),
                ("包含决策格式", "状态" in content or "Status" in content),
            ]

        self._validate_one_file("CONTEXT.md", ctx_path, ctx_checks, failed)
        self._validate_one_file("ADR.md", adr_path, adr_checks, failed)

        if failed:
            _chk(f"验证失败: {len(failed)} 项未通过", False)
            for item in failed:
                _out(f"    - {item}")
            return 1

        _chk("验证通过", True)
        return 0

    def audit_spec(self, spec_file: str, diff: str = "") -> int:
        """审计代码变更是否符合规范 (SPEC.md 内容即规范条目来源).

        此前审计对象错位: 把规范文件正文当 diff 审, 且文件缺失时
        「跳过并返回 0」构成 fail-open (仓库明文禁止)。现改为:
        审计对象是外部传入的 ``diff`` (代码变更); ``spec_file``
        只作规范来源与缺失时的失败信号。
        """
        _sec("规范审计")

        spec_path = Path(spec_file)
        if not spec_path.exists():
            # fail-open 整改 (优化方案 P0): 缺规范文件必须失败,
            # 调用方确需放行时显式接受风险 (见 --allow-missing-spec)。
            _chk(f"规范文件不存在: {spec_file}", False)
            return 1

        if not diff:
            # 无 diff 时拒绝以规范正文为审计对象: 规范必然引用被禁
            # 模式字面量 (如 ``eval(``), 自检必误报。调用方须显式
            # 传入代码变更 diff (CLI: --diff)。
            _chk("未提供待审计的 diff (需 --diff 传入代码变更)", False)
            return 1

        violations = self.auditor.audit(diff, "规范合规审计")
        passed = len(violations) == 0
        _chk(f"规范合规 ({len(violations)} 个违规)", passed)

        for v in violations:
            _out(f"  - {v}")

        return 0 if passed else 1

    def check_evolution(self) -> int:
        """检查规范演化机会"""
        _sec("规范演化分析")

        candidates = self.evolution.analyze_conflicts()
        _chk(f"演化机会: {len(candidates)} 个", True)

        for c in candidates:
            _out(f"  - {c}")

        return 0
