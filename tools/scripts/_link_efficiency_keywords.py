"""关键词提取与匹配辅助。"""

from __future__ import annotations

import re
from pathlib import Path

# 关键词映射 (保守: 用词形变化做模糊匹配, 不依赖 embedding)
KEYWORD_ALIASES = {
    "review": ["review", "code-review", "审查"],
    "fix": ["fix", "auto-fix", "修复", "auto_fix"],
    "test": ["test", "tdd", "测试", "coverage"],
    "context": ["context", "上下文", "window"],
    "prompt": ["prompt", "提示", "提示词"],
    "debug": ["debug", "调试", "diagnose"],
    "performance": ["performance", "perf", "性能", "benchmark"],
    "migration": ["migration", "迁移", "migrate"],
    "documentation": ["doc", "documentation", "文档"],
    "deployment": ["deploy", "deployment", "部署", "cicd"],
    "refactor": ["refactor", "重构"],
    "architecture": ["architecture", "架构", "design", "微服务", "microservice"],
    "rule": ["rule", "规则", "governance", "治理"],
    "data": ["data", "数据", "pipeline", "etl"],
    "api": ["api", "接口", "rest", "graphql"],
    "database": ["database", "db", "数据库", "sql"],
    "frontend": ["frontend", "前端", "web", "ui"],
    "mobile": ["mobile", "移动", "移动端", "app"],
    "devops": ["devops", "运维", "ci"],
    "ml": ["ml", "machine-learning", "机器学习", "model", "ai模型"],
    "agent": ["agent", "代理", "多agent", "multi-agent", "多-agent", "多 agent"],
    "scraping": ["scraping", "爬虫", "抓取", "crawler"],
    "service": ["service", "服务", "customer", "客服"],
}


def _extract_keywords(filepath: Path) -> set[str]:
    """从 markdown 文件提取关键词 (frontmatter tags + 标题 + description)。"""
    keywords: set[str] = set()
    try:
        content = filepath.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):  # noqa: BLE001 -- 读取 markdown 文件边界，失败返空关键词集
        return keywords
    keywords.update(_parse_frontmatter_keywords(content))
    keywords.update(_parse_h1_keywords(content))
    return keywords


def _parse_frontmatter_keywords(content: str) -> set[str]:
    """从 markdown frontmatter 提取 keywords (tags + description)。"""
    keywords: set[str] = set()
    fm_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not fm_match:
        return keywords
    fm = fm_match.group(1)
    # tags: ['a', 'b']
    for tag in re.findall(r"tags:\s*\[([^\]]*)\]", fm):
        for t in re.split(r"[,\s]+", tag):
            t = t.strip().strip("'\"")
            if t:
                keywords.add(t.lower())
    # description: 中文长句, 按词切
    desc_match = re.search(r"description:\s*[\"']?(.+?)[\"']?\s*$", fm, re.MULTILINE)
    if desc_match:
        for word in re.split(r"[\s,;:，。；：、\.\?!]+", desc_match.group(1)):
            w = word.strip().lower()
            if w and len(w) > 1:
                keywords.add(w)
    return keywords


def _parse_h1_keywords(content: str) -> set[str]:
    """从 markdown H1 标题提取 keywords。"""
    keywords: set[str] = set()
    for h1 in re.findall(r"^#\s+(.+)$", content, re.MULTILINE):
        for word in re.split(r"[\s,;:，。；：、\.\?!]+", h1):
            w = word.strip().lower()
            if w and len(w) > 1:
                keywords.add(w)
    return keywords


_ALIAS_GROUPS: tuple[tuple[str, ...], ...] = tuple(tuple(g) for g in KEYWORD_ALIASES.values())
_group_set_cache: dict[str, frozenset[int]] = {}


def _keyword_group_set(keyword: str) -> frozenset[int]:
    """计算 keyword（小写后）出现在哪些 alias group 里 (惰性缓存)。"""
    key = keyword.lower()
    cached = _group_set_cache.get(key)
    if cached is None:
        cached = frozenset(i for i, group in enumerate(_ALIAS_GROUPS) if key in group)
        _group_set_cache[key] = cached
    return cached


def _match_score(ai_kws: set[str], case_kws: set[str]) -> int:
    """两个关键词集合的重叠分数 (含 alias 展开)。

    k_lower==c_lower 得 2；否则若两者同在一个 group 得 1。
    """
    ai_items = [(k, k.lower(), _keyword_group_set(k)) for k in ai_kws]
    case_items = [(c, c.lower(), _keyword_group_set(c)) for c in case_kws]
    score = 0
    for k, kl, kg in ai_items:
        for c, cl, cg in case_items:
            if kl == cl:
                score += 2
            elif not kg.isdisjoint(cg):
                score += 1
    return score
