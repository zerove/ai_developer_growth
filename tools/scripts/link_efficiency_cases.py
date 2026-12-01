#!/usr/bin/env python3
"""效率文档 ↔ 案例双向链接补全脚本 (V2.15 Phase 18)。

双向交叉引用的目的:
- 治理层方法论文档 (docs/efficiency/ai-*.md) 引用真实案例
  → 增强可验证性，避免"空谈方法论"
- 案例库 (case-studies/*.md) 引用相关方法论
  → 增强可发现性，方便查阅原理

策略 (保守, 仅追加不修改):
1. 解析每个效率文档的 frontmatter tags/keywords
2. 扫描 case-studies 标题和 tags 找匹配
3. 追加 \"**相关案例**: [name](case-studies/xxx.md)\" 段
4. 同样在案例文档追加 \"**相关方法论**: [name](docs/efficiency/ai-xxx.md)\" 段
5. 已有引用则跳过 (不重复)

不做的事:
- 不强制 1:1 映射 (有 0 或多个匹配都允许)
- 不删现有内容
- 不创建新文件
- 不使用 LLM/embedding (纯字符串匹配, 离线可跑)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

try:  # python -m tools.scripts.X
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._link_efficiency_keywords import _ALIAS_GROUPS as _ALIAS_GROUPS  # noqa: E402, F401
from tools.scripts._link_efficiency_keywords import KEYWORD_ALIASES as KEYWORD_ALIASES  # noqa: E402, F401
from tools.scripts._link_efficiency_keywords import _extract_keywords as _extract_keywords  # noqa: E402
from tools.scripts._link_efficiency_keywords import _group_set_cache as _group_set_cache  # noqa: E402, F401
from tools.scripts._link_efficiency_keywords import _keyword_group_set as _keyword_group_set  # noqa: E402, F401
from tools.scripts._link_efficiency_keywords import _match_score as _match_score  # noqa: E402
from tools.scripts._link_efficiency_keywords import (
    _parse_frontmatter_keywords as _parse_frontmatter_keywords,  # noqa: E402, F401
)
from tools.scripts._link_efficiency_keywords import _parse_h1_keywords as _parse_h1_keywords  # noqa: E402, F401

REPO_ROOT = Path(__file__).resolve().parents[2]
EFFICIENCY_DIR = REPO_ROOT / "docs" / "efficiency"
CASE_STUDIES_DIR = REPO_ROOT / "docs" / "case-studies"


def _has_link(content: str, target_name: str) -> bool:
    """检查内容是否已引用 target_name。"""
    return target_name in content


def _collect_ai_to_case_links(
    ai_files: dict[Path, set[str]],
    case_files: dict[Path, set[str]],
    min_score: int,
) -> list[tuple[Path, str, str]]:
    """收集 ai-*.md → case-studies/*.md 链接 (相关案例)。

    ADR-014: 从 main 拆出。返回 (file_to_modify, header, link_line) 列表。
    """
    changes: list[tuple[Path, str, str]] = []
    for ai_path, ai_kws in ai_files.items():
        for case_path, case_kws in case_files.items():
            if _should_skip(case_path):
                continue
            score = _match_score(ai_kws, case_kws)
            if score < min_score:
                continue
            case_name = case_path.stem
            if _has_link(ai_path.read_text(encoding="utf-8", errors="ignore"), case_name):
                continue
            link_line = (
                f"- **相关案例**: [{case_name}]({os.path.relpath(case_path, EFFICIENCY_DIR).replace(os.sep, '/')})"
            )
            changes.append((ai_path, "## 相关案例", link_line))
    return changes


def _collect_case_to_ai_links(
    ai_files: dict[Path, set[str]],
    case_files: dict[Path, set[str]],
    min_score: int,
) -> list[tuple[Path, str, str]]:
    """收集 case-studies/*.md → ai-*.md 链接 (相关方法论)。

    ADR-014: 从 main 拆出。
    """
    changes: list[tuple[Path, str, str]] = []
    for case_path, case_kws in case_files.items():
        if _should_skip(case_path):
            continue
        for ai_path, ai_kws in ai_files.items():
            score = _match_score(ai_kws, case_kws)
            if score < min_score:
                continue
            ai_name = ai_path.stem
            if _has_link(case_path.read_text(encoding="utf-8", errors="ignore"), ai_name):
                continue
            link_line = (
                f"- **相关方法论**: [{ai_name}]({os.path.relpath(ai_path, case_path.parent).replace(os.sep, '/')})"
            )
            changes.append((case_path, "## 相关方法论", link_line))
    return changes


def _should_skip(case_path: Path) -> bool:
    """跳过模板/索引文件。"""
    return case_path.stem.startswith("TEMPLATE") or case_path.stem == "README"


def _print_plan(
    changes: list[tuple[Path, str, str]],
    ai_count: int,
    case_count: int,
) -> None:
    """打印补全计划。"""
    print(f"将补全 {len(changes)} 处交叉引用 ({ai_count} ai-docs × {case_count} cases):")
    for f, _header, line in changes[:10]:
        rel = f.relative_to(REPO_ROOT)
        print(f"  + {rel}: {line[:80]}")
    if len(changes) > 10:
        print(f"  ... 还有 {len(changes) - 10} 条")


def _apply_changes(changes: list[tuple[Path, str, str]]) -> int:
    """应用链接补全: 按文件分组, 追加段 + 链接。"""
    by_file: dict[Path, list[tuple[str, str]]] = {}
    for f, header, line in changes:
        by_file.setdefault(f, []).append((header, line))

    modified = 0
    for f, items in by_file.items():
        content = f.read_text(encoding="utf-8")
        for header, _ in items:
            if header not in content:
                content += f"\n\n{header}\n\n"
        for header, line in items:
            if line not in content:
                content = content.replace(header, f"{header}\n\n{line}", 1)
        f.write_text(content, encoding="utf-8")
        modified += 1
    return modified


def main() -> int:
    """CLI 入口: 解析参数 + 调度。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只打印计划, 不修改文件",
    )
    parser.add_argument(
        "--min-score",
        type=int,
        default=2,
        help="最低匹配分数, 默认 2 (避免噪声链接)",
    )
    args = parser.parse_args()

    if not EFFICIENCY_DIR.exists() or not CASE_STUDIES_DIR.exists():
        print(f"❌ 目录不存在: {EFFICIENCY_DIR} 或 {CASE_STUDIES_DIR}")
        return 1

    ai_files = {f: _extract_keywords(f) for f in EFFICIENCY_DIR.glob("ai-*.md")}
    case_files = {f: _extract_keywords(f) for f in CASE_STUDIES_DIR.glob("*.md")}

    changes = _collect_ai_to_case_links(ai_files, case_files, args.min_score)
    changes.extend(_collect_case_to_ai_links(ai_files, case_files, args.min_score))

    if not changes:
        print("✅ 全部已交叉引用, 无需补全")
        return 0

    _print_plan(changes, len(ai_files), len(case_files))

    if args.dry_run:
        print("\n--dry-run 模式, 未修改文件")
        return 0

    modified = _apply_changes(changes)
    print(f"\n✅ 修改 {modified} 个文件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
