#!/usr/bin/env python3
"""检查 docs 子目录索引是否覆盖新增文档（低风险防孤岛）。"""

from __future__ import annotations

import sys

try:
    from tools.scripts import _bootstrap  # noqa: F401
except ModuleNotFoundError:
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._common import get_project_root  # noqa: E402

CHECK_DIRS = ("docs/guides", "docs/devops")


def main() -> int:
    root = get_project_root()
    missing: list[str] = []
    for rel in CHECK_DIRS:
        d = root / rel
        readme = d / "README.md"
        if not d.exists() or not readme.exists():
            continue
        text = readme.read_text(encoding="utf-8")
        for md in sorted(d.glob("*.md")):
            if md.name == "README.md":
                continue
            if md.name not in text and str(md.relative_to(root)) not in text:
                missing.append(str(md.relative_to(root)))
    if missing:
        print("❌ 索引未覆盖文档:")
        for m in missing:
            print(f"   - {m}")
        return 1
    print("✅ docs/guides 与 docs/devops 索引覆盖完整")
    return 0


if __name__ == "__main__":
    sys.exit(main())
