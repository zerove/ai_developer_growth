"""上下文同步核心组件 (ADR-090 自 context_sync 拆出, 结构限额)。

仅存放被拆出的组件类 (配置/切片/审计/架构防护/合成/Git 分析/测试运行/并行执行/演化);
工作流编排在 _context_manager, 入口在 context_sync 主模块转发保留。
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from tools.scripts._common import git_changed_files as _git_changed_files
from tools.scripts._common import run_command

# CONTEXT.md 中每条同步记录的行首标记。头部识别与窗口裁剪共用同一常量，
# 避免两处字面量漂移导致头部被误判成记录的一部分。
_ENTRY_PREFIX = "## 更新记录:"


@dataclass
class ContextConfig:
    context_file: str = "CONTEXT.md"
    adr_file: str = "ADR.md"
    spec_file: str = "SPEC.md"
    test_timeout: int = 30
    max_retries: int = 3
    executor_max_workers: int = 4
    # CONTEXT.md 滚动窗口: 保留最近 N 条更新记录（0 = 不限制）。
    # 背景: 50 条实测 1507 行，同步日志占 80%，持续稀释 AI 上下文质量；
    # 5 条足以保留近期变更，更早记录在 git log / ADR 中可查。
    max_update_entries: int = 5


class ContextSlicer:
    """上下文切片器 - 提取相关文件内容"""

    def slice(self, files: list[str]) -> str:
        parts = []
        for f in files:
            path = Path(f)
            if path.exists():
                content = path.read_text(encoding="utf-8")
                parts.append(f"=== {f} ===\n{content}")
            else:
                parts.append(f"=== {f} === (不存在)")
        return "\n\n".join(parts) if parts else "(无相关上下文)"


class SpecAuditor:
    """规范审计器 - 检查代码是否符合项目规范"""

    def __init__(self, config: ContextConfig) -> None:
        self.config = config

    def audit(self, diff: str, task: str) -> list[str]:
        violations = []

        # 检查硬编码密钥
        if re.search(r"(password|secret|key|token)\s*=\s*['\"][^'\"]+['\"]", diff, re.IGNORECASE):
            violations.append("检测到可能的硬编码密钥")

        # 检查 eval/exec
        if re.search(r"\b(eval|exec)\s*\(", diff):
            violations.append("检测到 eval/exec 调用，存在代码注入风险")

        # 检查 SQL 注入模式
        if re.search(r"(execute|query)\s*\(.+\+.+\)", diff):
            violations.append("检测到可能的 SQL 拼接，建议使用参数化查询")

        # 检查未指定异常类型的异常捕获
        # 早前条件为 `has_bare and not has_specific`，导致只要 diff 里出现
        # 任意一个 `except ValueError:`，所有裸 `except:` 都会被放过——实测
        # "2 个裸 except + 1 个具体异常" 报 0 项违规。此处意图是"检出裸
        # except 子句"，故只按裸 except 是否存在判定。
        if re.search(r"except\s*:", diff):
            violations.append("检测到未指定异常类型的捕获，建议指定具体异常类型")

        return violations


class ArchitectureGuard:
    """架构防护 - 检查设计偏移"""

    def check_design_drift(self, design_doc: str, task: str) -> str:
        issues = []

        if "TODO" in design_doc or "FIXME" in design_doc:
            issues.append("设计文档包含 TODO/FIXME，需细化")

        if len(design_doc) < 200:
            issues.append("设计文档过于简短，可能缺少关键细节")

        if "JSON" not in design_doc and "sub-task" not in design_doc.lower():
            issues.append("设计文档缺少子任务分解 JSON 格式")

        if not issues:
            return "✅ 无架构偏移风险"
        return "⚠️ 架构偏移检查:\n" + "\n".join(f"  - {i}" for i in issues)


class ContextSynthesizer:
    """上下文合成器 - 更新 CONTEXT.md

    输出守卫（P2-3）: 变更摘要只含结构化统计与文件名列表，
    绝不嵌入 diff 原文，防止 diff 标记行（+/@@/diff --git）污染文档。
    """

    # diff 原文特征前缀: 写入前检测到即拒绝（防回潮）
    _DIFF_MARKERS = ("diff --git ", "@@ ", "+++ b/", "--- a/")

    @classmethod
    def summarize_diff(cls, diff: str, max_files: int = 20) -> str:
        """把 raw diff 压缩为结构化摘要: 文件清单 + 增删行数统计。"""
        files: list[str] = []
        added = removed = 0
        for line in diff.splitlines():
            if line.startswith("diff --git "):
                parts = line.split(" b/", 1)
                files.append(parts[1] if len(parts) == 2 else line)
            elif line.startswith("+++") or line.startswith("---"):
                continue
            elif line.startswith("+"):
                added += 1
            elif line.startswith("-"):
                removed += 1
        summary_lines = [f"- 变更文件 {len(files)} 个 (+{added} / -{removed} 行)"]
        summary_lines.extend(f"  - {f}" for f in files[:max_files])
        if len(files) > max_files:
            summary_lines.append(f"  - ... 等共 {len(files)} 个文件")
        return "\n".join(summary_lines)

    def synthesize_context_update(self, diff: str, task: str, current_context: str, max_update_entries: int = 5) -> str:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        entry = f"{_ENTRY_PREFIX} {timestamp}\n\n### 任务\n{task}\n\n### 变更摘要\n{self.summarize_diff(diff)}"
        self.guard_no_diff_raw(entry)

        header, entries_text = self._split_header_and_entries(current_context)

        # 组装顺序: 固定头部 -> 新记录 -> 历史记录。
        # 头部必须排在所有 '## 更新记录:' 之前。若新记录排在最前，裁剪逻辑会把
        # "新记录 + 头部 + 历史记录" 整段当成"新记录"的正文（记录边界只由下一个
        # '## 更新记录:' 决定），头部因而落入滚动窗口，50 次同步后被静默丢弃 ——
        # 2026-08-23 CONTEXT.md 项目概述/状态就是这样消失的（ADR-061）。
        content = "\n\n".join(p for p in (header, entry, entries_text) if p)

        # 滚动窗口: 只保留最近 N 条更新记录，防止文件无限膨胀
        if max_update_entries > 0:
            content = self._prune_update_entries(content, max_update_entries)

        return content.strip()

    @classmethod
    def guard_no_diff_raw(cls, content: str) -> None:
        """输出守卫: 内容含 diff 原文特征行时抛错，阻断写入。"""
        marker_union = "|".join(re.escape(m) for m in cls._DIFF_MARKERS)
        pat = "^(" + marker_union + ")"
        for line in content.splitlines():
            if re.match(pat, line):
                raise ValueError(f"CONTEXT.md 更新内容混入 diff 原文行: {line[:60]!r}")

    @staticmethod
    def _split_header_and_entries(content: str) -> tuple[str, str]:
        """把 CONTEXT.md 切成 (固定头部, 更新记录区)。

        固定头部指首个 '## 更新记录:' 之前的内容（项目概述 / 状态 / 术语等），
        它必须始终独立于滚动窗口存在，否则窗口裁剪会连同项目上下文一起丢弃。
        """
        lines = content.splitlines()
        first = next((i for i, line in enumerate(lines) if line.startswith(_ENTRY_PREFIX)), None)
        if first is None:
            # 无任何更新记录: 整份都是固定头部
            return content.strip(), ""
        return "\n".join(lines[:first]).strip(), "\n".join(lines[first:]).strip()

    @staticmethod
    def _render(header: str, entries: list[str], pruned: int) -> str:
        """按 [固定头部区, 更新记录区] 组装文档，保证头部永远排在记录之前。"""
        chunks: list[str] = []
        if header:
            chunks.append(header)
        if entries:
            chunks.append("\n\n".join(entries))
        result = "\n\n".join(chunks)
        if not result:
            result = ""
        if pruned > 0:
            result += f"\n\n<!-- 滚动窗口: 已自动裁剪 {pruned} 条旧更新记录 -->\n"
        return result

    @staticmethod
    def _prune_update_entries(content: str, max_entries: int) -> str:
        """按 '## 更新记录:' 标题切分，保留头部说明 + 最近 N 条记录。

        首个更新记录之前的所有内容（项目概述等）视为固定头部原样保留，
        且始终排在更新记录之前 —— 头部不参与窗口裁剪。
        """
        header, entries_text = ContextSynthesizer._split_header_and_entries(content)
        if not entries_text:
            return content  # 无更新记录, 原样返回

        lines = entries_text.splitlines()
        starts = [i for i, line in enumerate(lines) if line.startswith(_ENTRY_PREFIX)]
        entries = []
        for idx, start in enumerate(starts):
            end = starts[idx + 1] if idx + 1 < len(starts) else len(lines)
            entries.append("\n".join(lines[start:end]).strip("\n"))

        kept = entries[:max_entries]
        pruned = len(entries) - len(kept)
        return ContextSynthesizer._render(header, kept, pruned)


class GitAnalyzer:
    """Git 变更分析器"""

    def get_changed_files(self, since: str = "HEAD~1", cwd: Path | None = None) -> list[str]:
        """变更文件列表（ADR-093 委托 _common 真源；保留 str 返回契约）。

        旧实现无过滤，删除文件会出现在列表中；改用真源默认 ACMR 后
        删除项被排除，context-sync 的存在性使用方不受影响。
        """
        return [str(p) for p in _git_changed_files(since, cwd=cwd)]

    def get_diff(self, since: str = "HEAD~1", cwd: Path | None = None) -> str:
        code, output = run_command(["git", "diff", since], cwd=cwd)
        if code == 0:
            return str(output)
        return ""


class TestRunner:
    """测试运行器"""

    def __init__(self, timeout: int = 30) -> None:
        self.timeout = timeout

    def run_test(self, test_code: str, target_files: list[str]) -> TestResult:
        # 写入临时测试文件
        import tempfile

        with tempfile.NamedTemporaryFile(mode="w", suffix="_test.py", delete=False, encoding="utf-8") as f:
            f.write(test_code)
            test_file = f.name

        try:
            code, output = run_command(
                [sys.executable, "-m", "pytest", test_file, "-v", "--tb=short"], timeout=self.timeout
            )
            return TestResult(success=code == 0, output=output)
        finally:
            try:
                os.unlink(test_file)
            except OSError:
                pass


@dataclass
class TestResult:
    success: bool
    output: str


class ParallelExecutor:
    """并行执行器"""

    def __init__(self, max_workers: int = 4) -> None:
        self.max_workers = max_workers

    def execute(self, tasks: list[dict[str, object]], worker_fn: Callable[[dict[str, object]], str]) -> dict[str, str]:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        results: dict[str, str] = {}
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_task = {executor.submit(worker_fn, task): task for task in tasks}
            for future in as_completed(future_to_task):
                task = future_to_task[future]
                try:
                    results[str(task["id"])] = future.result()
                except Exception as e:  # noqa: BLE001 -- 线程池 worker 为外部边界，失败记 Error 字符串继续
                    results[str(task["id"])] = f"Error: {e}"
        return results


class SpecificationEvolution:
    """规范演化分析"""

    def analyze_conflicts(self) -> list[dict[str, object]]:
        # 简化版：返回空列表
        return []
