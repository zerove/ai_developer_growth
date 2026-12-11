"""治理文档验证器 agent 入口实现(ADR-090 自 .jcode/scripts 迁入)。

用法:
    python -m tools.scripts.agents.governance_docs_validator validate
    python -m tools.scripts.agents.governance_docs_validator check-index
    python -m tools.scripts.agents.governance_docs_validator sync-refs
    python -m tools.scripts.agents.governance_docs_validator full

`.jcode/scripts/governance-docs-validator.py` 为转发壳, 调用方式保持不变。
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

from tools.scripts._common import GOVERNANCE_DOCS, get_project_root, print_check, print_section

REQUIRED_FIELDS = ["title", "description", "category", "tags", "difficulty"]


def extract_frontmatter(content: str) -> tuple[dict[str, str], str]:
    """提取 YAML frontmatter"""
    if not content.startswith("---"):
        return {}, content

    end_idx = content.find("---", 3)
    if end_idx == -1:
        return {}, content

    fm_str = content[3:end_idx].strip()
    body = content[end_idx + 3 :].strip()

    frontmatter: dict[str, str] = {}
    for line in fm_str.split("\n"):
        if ":" in line:
            key, value = line.split(":", 1)
            frontmatter[key.strip()] = value.strip().strip('"').strip("'")

    return frontmatter, body


def validate() -> int:
    """验证治理层文档格式完整性"""
    print_section("治理文档格式验证")
    issues: list[str] = []
    root = get_project_root()

    for doc_path in GOVERNANCE_DOCS:
        path = root / doc_path
        if not path.exists():
            issues.append(f"Missing: {doc_path}")
            continue

        content = path.read_text(encoding="utf-8")
        fm, body = extract_frontmatter(content)

        if not fm:
            issues.append(f"{doc_path}: Missing or empty frontmatter")
            continue

        for field in REQUIRED_FIELDS:
            if field not in fm:
                issues.append(f"{doc_path}: Missing field '{field}'")

        if "title" in fm:
            title = fm["title"]
            if not title.endswith(")"):
                issues.append(f"{doc_path}: Title missing English suffix in parentheses")

        valid_categories = ["认知层", "学习层", "效率层", "工具层", "治理层"]
        if "category" in fm and fm["category"] not in valid_categories:
            issues.append(f"{doc_path}: Invalid category '{fm['category']}'")

        if "## 导航" not in body and "## Navigation" not in body:
            issues.append(f"{doc_path}: Missing navigation section")

        if "相关文档" not in body and "See Also" not in body:
            issues.append(f"{doc_path}: Missing related docs section")

        h2_count = len(re.findall(r"^## ", body, re.MULTILINE))
        if h2_count < 3:
            issues.append(f"{doc_path}: Only {h2_count} sections (minimum 3 required)")

    passed = len(issues) == 0
    print_check(f"治理文档 ({len(GOVERNANCE_DOCS)} 个)", passed)
    if issues:
        for issue in issues:
            print(f"  - {issue}")
    return 0 if passed else 1


def check_index() -> int:
    """验证治理层索引完整性"""
    print_section("索引完整性验证")
    issues: list[str] = []
    root = get_project_root()

    # 检查 GOVERNANCE.md
    governance_path = root / "GOVERNANCE.md"
    if governance_path.exists():
        content = governance_path.read_text(encoding="utf-8")
        for doc_path in GOVERNANCE_DOCS:
            doc_name = Path(doc_path).stem
            if doc_name not in content:
                issues.append(f"GOVERNANCE.md: Missing reference to {doc_name}")
    else:
        issues.append("GOVERNANCE.md not found")

    # 检查 INDEX.md (可选索引: 仅在存在时校验, 项目可能用 docs/MOC.md 替代)
    index_path = root / "INDEX.md"
    if index_path.exists():
        content = index_path.read_text(encoding="utf-8")
        for doc_path in GOVERNANCE_DOCS:
            doc_name = Path(doc_path).stem
            if doc_name not in content:
                issues.append(f"INDEX.md: Missing reference to {doc_name}")

    # 检查 CLAUDE.md (可选: AI 助手入口文件不一定存在于所有项目)
    claude_path = root / "CLAUDE.md"
    if claude_path.exists():
        content = claude_path.read_text(encoding="utf-8")
        for doc_path in GOVERNANCE_DOCS:
            doc_name = Path(doc_path).stem
            if doc_name not in content:
                issues.append(f"CLAUDE.md: Missing reference to {doc_name}")

    passed = len(issues) == 0
    print_check("索引完整性", passed)
    if issues:
        for issue in issues:
            print(f"  - {issue}")
    return 0 if passed else 1


def sync_refs() -> int:
    """同步治理文档引用"""
    print_section("同步交叉引用")
    fixed = 0
    root = get_project_root()

    for doc_path in GOVERNANCE_DOCS:
        path = root / doc_path
        if not path.exists():
            continue

        content = path.read_text(encoding="utf-8")
        modified = False

        # 守卫须匹配实际插入的 wikilink；早前检查 "GOVERNANCE.md"（带 .md）导致守卫恒真，
        # 每次 CI 跑 sync-refs 都重复追加（实证：ai-sdlc.md 已有重复行）。
        if "[[GOVERNANCE" not in content:
            if "相关文档" in content:
                content = content.replace("相关文档", "相关文档\n- [[GOVERNANCE|通用治理标准]]")
                modified = True
            elif "See Also" in content:
                content = content.replace("See Also", "See Also\n- [[GOVERNANCE|通用治理标准]]")
                modified = True

        if modified:
            path.write_text(content, encoding="utf-8")
            fixed += 1
            print(f"  Fixed: {doc_path}")

    print_check(f"同步完成 (修复 {fixed} 个文件)", True)
    return 0


def full() -> int:
    """运行完整验证"""
    print_section("🚀 治理文档完整验证")

    results = []
    results.append(("文档格式", validate()))
    results.append(("索引完整性", check_index()))

    failed = [name for name, code in results if code != 0]
    if failed:
        print(f"\n❌ 失败: {', '.join(failed)}")
        return 1
    else:
        print("\n✅ 所有检查通过")
        return 0


def main(argv: list[str] | None = None) -> int:
    """分派 action 并返回退出码; argv 缺省取 sys.argv[1:]。"""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("用法: governance-docs-validator.py <action>")
        print("Actions: validate, check-index, sync-refs, full")
        return 1

    action = args[0]
    actions: dict[str, Callable[[], int]] = {
        "validate": validate,
        "check-index": check_index,
        "sync-refs": sync_refs,
        "full": full,
    }

    handler = actions.get(action)
    if handler is None:
        print(f"❌ 未知 action: {action}")
        print(f"可用 actions: {', '.join(actions.keys())}")
        return 1
    return handler()


if __name__ == "__main__":
    raise SystemExit(main())
