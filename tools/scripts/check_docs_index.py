#!/usr/bin/env python3
"""检查 docs 子目录索引是否覆盖新增文档（低风险防孤岛）。"""

from __future__ import annotations

import argparse
import sys

try:
    from tools.scripts import _bootstrap  # noqa: F401
except ModuleNotFoundError:
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._common import get_project_root  # noqa: E402

DEFAULT_DIRS = ("docs/guides", "docs/devops")
SKIP_DIRS = {"docs/adr", "docs/case-studies", "docs/assets", "docs/archive"}


def _looks_like_index(text: str) -> bool:
    return "## 导航" in text or ("| 文档 |" in text and "README" not in text.splitlines()[0])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查 docs 索引覆盖")
    parser.add_argument("--all", action="store_true", help="扫描 docs 下所有带索引 README 的目录")
    args = parser.parse_args(argv)

    root = get_project_root()
    missing: list[str] = []
    if args.all:
        readmes = sorted((root / "docs").rglob("README.md"))
    else:
        readmes = [root / rel / "README.md" for rel in DEFAULT_DIRS]
    for readme in readmes:
        d = readme.parent
        if not readme.exists() or not d.exists():
            continue
        rel_dir = str(d.relative_to(root))
        if rel_dir in SKIP_DIRS:
            continue
        text = readme.read_text(encoding="utf-8")
        if not _looks_like_index(text):
            continue
        for md in sorted(d.glob("*.md")):
            if md.name == "README.md":
                continue
            rel = str(md.relative_to(root))
            if md.name not in text and rel not in text:
                missing.append(rel)
    if missing:
        print("❌ 索引未覆盖文档:")
        for m in missing:
            print(f"   - {m}")
        return 1
    scope = "docs 全量索引目录" if args.all else "docs/guides 与 docs/devops"
    print(f"✅ {scope} 索引覆盖完整")
    return 0


if __name__ == "__main__":
    sys.exit(main())
