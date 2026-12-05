"""
Rule-to-Docs Mapping — 知识库-规则联动模块

为每条规则推荐相关文档（docs/ 目录下的指南、案例、最佳实践）。
在 checker.py 输出中附加 `related_docs` 字段，帮助开发者速查。

用法:
    python rule_docs_mapper.py --rebuild    # 重建映射索引
    python rule_docs_mapper.py --query py-bare-except  # 查询规则的关联文档
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, cast

from ._rule_docs_mapper_parse import (
    _KNOWN_YAML_KEYS,
    _KV_KEYS,
    _LANG_ALIASES,
    _extract_filename_keywords,
    _extract_frontmatter_keywords,
    _extract_title_keywords,
    _field_keywords,
    _id_part_keywords,
    _load_rules_from_yml,
    _parse_kv_line,
    _parse_tags_line,
    _parse_yaml_line,
    _simple_parse_rules,
    extract_keywords_from_rule,
)

# ─────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DOCS_DIR = PROJECT_ROOT / "docs"
CASE_STUDIES_DIR = PROJECT_ROOT / "docs" / "case-studies"
MAPPING_CACHE = PROJECT_ROOT / ".jcode" / "rule-docs-mapping.json"

# 规则 ID → docs 关键词映射
# 自动生成的映射将会补充这些内置映射
BUILTIN_MAPPINGS: dict[str, list[dict[str, str]]] = {
    "py-bare-except": [
        {"path": "docs/learning/python-basics.md", "reason": "Python 异常处理最佳实践"},
        {"path": "docs/mindset/error-handling.md", "reason": "错误处理思维方式"},
    ],
    "py-eval-exec": [
        {"path": "docs/security/secure-coding.md", "reason": "安全编码指南"},
        {"path": "docs/mindset/security-mindset.md", "reason": "安全思维方式"},
    ],
    "py-assert-instead-of-if": [
        {"path": "docs/learning/python-basics.md", "reason": "assert 用法注意事项"},
    ],
    "ts-any-usage": [
        {
            "path": "docs/learning/typescript-best-practices.md",
            "reason": "TypeScript 类型安全最佳实践",
        },
    ],
    "ts-ignore-comment": [
        {
            "path": "docs/learning/typescript-best-practices.md",
            "reason": "@ts-ignore 替代方案",
        },
    ],
    "rs-unsafe-code": [
        {"path": "docs/learning/rust-safety.md", "reason": "Rust 安全编程"},
    ],
    "sql-injection": [
        {"path": "docs/security/secure-coding.md", "reason": "SQL 注入防护"},
    ],
}


def extract_keywords_from_docs(docs_dir: Path) -> dict[str, list[str]]:
    """
    扫描 docs/ 目录，提取每篇文档的关键词。
    关键词来自标题、tags frontmatter、一级/二级标题。
    """
    doc_keywords: dict[str, list[str]] = {}

    for md_file in sorted(docs_dir.rglob("*.md")):
        rel_path = md_file.relative_to(PROJECT_ROOT)
        keywords: list[str] = []
        content = md_file.read_text(encoding="utf-8", errors="ignore")

        # 从 frontmatter 提取 tags
        fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
        if fm_match:
            keywords.extend(_extract_frontmatter_keywords(fm_match.group(1)))

        # 从标题提取
        keywords.extend(_extract_title_keywords(content))

        # 文件名也是关键词
        keywords.extend(_extract_filename_keywords(md_file))

        if keywords:
            doc_keywords[str(rel_path)] = list(set(keywords))

    return doc_keywords


def _scan_documents(docs_dir: Path, case_studies: bool) -> dict[str, list[str]]:
    """Scan documents and case studies for keywords."""
    doc_keywords = extract_keywords_from_docs(docs_dir)
    if case_studies and CASE_STUDIES_DIR.exists():
        cs_keywords = extract_keywords_from_docs(CASE_STUDIES_DIR)
        doc_keywords.update(cs_keywords)
    return doc_keywords


def _load_all_rules(rule_dir: Path | None) -> dict[str, dict[str, Any]]:
    """Load all rules from language and framework directories."""
    all_rules: dict[str, dict[str, Any]] = {}
    rule_path = rule_dir or (PROJECT_ROOT / "ai-dev-framework" / "languages")
    _load_rules_from_directory(rule_path, all_rules)

    # Also load framework rules
    framework_dir = PROJECT_ROOT / "ai-dev-framework" / "frameworks"
    _load_rules_from_directory(framework_dir, all_rules)
    return all_rules


def _load_rules_from_directory(directory: Path, all_rules: dict[str, dict[str, Any]]) -> None:
    """从单目录加载所有 anti_patterns.yml 规则 (模块级 helper, 内部修改 all_rules)."""
    if not directory.exists():
        return
    for lang_dir in sorted(directory.iterdir()):
        if not lang_dir.is_dir():
            continue
        rules_file = lang_dir / "rules.d" / "anti_patterns.yml"
        if not rules_file.exists():
            continue
        for rule in _load_rules_from_yml(rules_file):
            rule_id = rule.get("id", "")
            if rule_id:
                all_rules[rule_id] = rule


def _match_rule_to_docs(
    rule_id: str,
    rule_data: dict[str, Any],
    doc_keywords: dict[str, list[str]],
) -> list[dict[str, str]]:
    """Match a single rule to relevant documents."""
    rule_keywords = set(extract_keywords_from_rule(rule_id, rule_data))
    scored_docs: list[tuple[int, str, str]] = []  # (score, path, reason)

    for doc_path, kw_list in doc_keywords.items():
        doc_kw_set = set(kw_list)
        overlap = rule_keywords & doc_kw_set
        if overlap:
            reason_keywords = list(overlap)[:3]
            scored_docs.append((len(overlap), doc_path, f"关联关键词: {', '.join(reason_keywords)}"))

    # Take top 3
    scored_docs.sort(key=lambda x: -x[0])
    top_docs = [
        {"path": doc_path, "reason": reason}
        for score, doc_path, reason in scored_docs[:3]
        if score >= 2  # At least 2 keyword overlap
    ]

    # Merge built-in mappings
    builtin = BUILTIN_MAPPINGS.get(rule_id, [])
    seen_paths = {d["path"] for d in top_docs}
    for b in builtin:
        if b["path"] not in seen_paths:
            top_docs.append(b)
            seen_paths.add(b["path"])

    return top_docs


def build_mapping(
    rule_dir: Path | None = None,
    docs_dir: Path | None = None,
    case_studies: bool = True,
) -> dict[str, list[dict[str, str]]]:
    """
    构建完整的规则→文档映射。
    对每条规则，通过关键词匹配找出最相关的 1-3 篇文档。
    """
    # 同 rebuild_mapping: 调用时再取 DOCS_DIR, 否则 monkeypatch 无效。
    if docs_dir is None:
        docs_dir = DOCS_DIR
    # 1. 扫描文档关键词
    doc_keywords = _scan_documents(docs_dir, case_studies)

    # 2. 加载所有规则（直接解析 YAML）
    all_rules = _load_all_rules(rule_dir)

    # 3. 匹配：规则关键词 vs 文档关键词
    mapping: dict[str, list[dict[str, str]]] = {}
    for rule_id, rule_data in all_rules.items():
        top_docs = _match_rule_to_docs(rule_id, rule_data, doc_keywords)
        if top_docs:
            mapping[rule_id] = top_docs

    return mapping


def rebuild_mapping(
    rule_dir: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, list[dict[str, str]]]:
    """重建映射索引并写入缓存。"""
    # 默认值在**调用时**解析, 而不是在定义/导入时绑定成常量。
    # 写成 `output_path: Path = MAPPING_CACHE` 会在导入那一刻把当时的
    # 路径固化成默认参数, 之后 monkeypatch 模块属性 MAPPING_CACHE
    # 也不会生效 —— 测试于是读到仓库真实文件, 变成依赖工作区状态的
    # 随机失败 (实测: 该用例在基线上偶发红)。
    if output_path is None:
        output_path = MAPPING_CACHE
    print("Building rule-docs mapping...")
    mapping = build_mapping(rule_dir=rule_dir)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(mapping, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"✅ Mapping saved: {output_path} ({len(mapping)} rules mapped)")
    return mapping


def query_mapping(rule_id: str, mapping_path: Path | None = None) -> list[dict[str, str]]:
    """查询单条规则的关联文档。"""
    # 同 rebuild_mapping: 必须在调用时读 MAPPING_CACHE, 否则
    # monkeypatch 无法替换它 (见上方说明)。
    if mapping_path is None:
        mapping_path = MAPPING_CACHE
    if not mapping_path.exists():
        print("Mapping not found. Run with --rebuild first.")
        return []
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    return cast(list[dict[str, str]], mapping.get(rule_id, []))


# ─────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(description="Rule-to-Docs mapping tool")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild mapping index")
    parser.add_argument("--query", type=str, help="Query docs for a rule ID")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    if args.rebuild:
        mapping = rebuild_mapping()
        if args.json:
            print(json.dumps(mapping, ensure_ascii=False, indent=2))
        return 0

    if args.query:
        results = query_mapping(args.query)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
            return 0

        if not results:
            print(f"No docs found for rule: {args.query}")
            return 1
        print(f"\n📚 Docs related to '{args.query}':\n")
        for i, doc in enumerate(results, 1):
            print(f"  {i}. {doc['path']}")
            print(f"     ↳ {doc['reason']}")
        print()
        return 0

    parser.print_help()
    return 1


__all__ = [
    "BUILTIN_MAPPINGS",
    "CASE_STUDIES_DIR",
    "DOCS_DIR",
    "MAPPING_CACHE",
    "PROJECT_ROOT",
    "_KNOWN_YAML_KEYS",
    "_KV_KEYS",
    "_LANG_ALIASES",
    "_extract_filename_keywords",
    "_extract_frontmatter_keywords",
    "_extract_title_keywords",
    "_field_keywords",
    "_id_part_keywords",
    "_load_all_rules",
    "_load_rules_from_directory",
    "_load_rules_from_yml",
    "_match_rule_to_docs",
    "_parse_kv_line",
    "_parse_tags_line",
    "_parse_yaml_line",
    "_scan_documents",
    "_simple_parse_rules",
    "build_mapping",
    "extract_keywords_from_docs",
    "extract_keywords_from_rule",
    "main",
    "query_mapping",
    "rebuild_mapping",
]


if __name__ == "__main__":
    sys.exit(main())
