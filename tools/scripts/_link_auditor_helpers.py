"""Pure helpers for ``tools.scripts.link_auditor`` (ADR-088 split)."""

from __future__ import annotations

import os
import re

# 不扫描这些目录（虚拟环境/缓存/VCS 产物里的 .md 不是知识库，且会破坏断链判定）
EXCLUDED_DIRS = {
    ".venv",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".hypothesis",
    ".cache",
    ".tox",
    "node_modules",
    ".nox",
    ".eggs",
    "site-packages",
    ".semantic_graph.json",
}


def _is_skipped_dir(root: str, directory: str, skip_dirs: set[str]) -> bool:
    """判断目录是否应跳过 (模板目录, 模块级 helper).

    Args:
        root: 当前遍历的根目录
        directory: 扫描根目录
        skip_dirs: 跳过的相对路径集合

    Returns:
        True 表示应跳过
    """
    rel_root = os.path.relpath(root, directory)
    return any(rel_root.startswith(skip) for skip in skip_dirs)


def _is_skippable_target(target_path: str, placeholder_pattern: re.Pattern[str]) -> bool:
    """判断 wikilink target 是否应跳过 (外部/锚点/占位符, 模块级 helper).

    Args:
        target_path: wikilink target 路径
        placeholder_pattern: 占位符正则

    Returns:
        True 表示应跳过
    """
    if target_path.startswith(("http://", "https://", "#")):
        return True
    if placeholder_pattern.match(target_path):
        return True
    return False


def _strip_code_blocks(content: str) -> str:
    """Remove content inside fenced code blocks to avoid false positives."""
    # Remove ``` blocks (```...```)
    content = re.sub(r"```[\s\S]*?```", "", content)
    # Remove ~~~ blocks (~~~...~~~)
    content = re.sub(r"~~~[\s\S]*?~~~", "", content)
    # Remove inline code (`...`)
    content = re.sub(r"`[^`]+`", "", content)
    return content


def find_moc_unreferenced_indexes(directory: str = ".", moc_path: str = "docs/MOC.md") -> list[str]:
    """返回 docs/MOC.md 未直接引用的层索引 (docs/<层>/README.md)."""
    docs_dir = os.path.join(directory, "docs")
    moc_file = os.path.join(directory, moc_path)
    if not os.path.isfile(moc_file):
        return []

    with open(moc_file, encoding="utf-8") as f:
        moc_text = f.read().replace("\\|", "|")

    try:
        layers = sorted(os.listdir(docs_dir))
    except OSError:
        return []

    orphans: list[str] = []
    for layer in layers:
        if layer == "archive":
            # 归档目录收录已停止维护的历史资产, 不是知识层, 不入 MOC 导航
            continue
        if not os.path.isfile(os.path.join(docs_dir, layer, "README.md")):
            continue
        # MOC 以 [[docs/<层>/README|标题]] 或相对路径引用
        if f"docs/{layer}/README" not in moc_text and f"{layer}/README" not in moc_text:
            orphans.append(f"docs/{layer}/README.md")
    return orphans
