"""TF-IDF 文档与同义词模型。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Document:
    """Document representation."""

    id: str
    title: str
    content: str
    doc_type: str
    tags: list[str] = field(default_factory=list)
    category: str = ""
    difficulty: str = ""


@dataclass
class SearchResult:
    """Search result with score."""

    doc: Document
    score: float
    snippet: str
    match_terms: list[str]


class SynonymDictionary:
    """Synonym dictionary for query expansion."""

    def __init__(self) -> None:
        """Initialize the synonym dictionary."""
        self.synonyms: dict[str, set[str]] = {}
        self._load_default_synonyms()

    def _load_default_synonyms(self) -> None:
        """Load default Chinese synonyms for tech terms."""
        default_synonyms = {
            # AI 相关
            "人工智能": {"ai", "机器学习", "深度学习"},
            "ai": {"人工智能", "机器学习", "深度学习"},
            "机器学习": {"ai", "人工智能", "ml", "machine learning"},
            "深度学习": {"ai", "人工智能", "神经网络", "dl"},
            "大语言模型": {"llm", "大模型", "语言模型"},
            "llm": {"大语言模型", "大模型", "语言模型"},
            # 开发相关
            "前端": {"frontend", "客户端", "界面"},
            "后端": {"backend", "服务端", "服务器"},
            "全栈": {"fullstack", "全栈开发"},
            "微服务": {"microservice", "微服务架构"},
            "api": {"接口", "api接口", "restful"},
            # 工具相关
            "代码审查": {"code review", "代码评审", "cr"},
            "单元测试": {"unit test", "ut", "单元测试"},
            "集成测试": {"integration test", "it"},
            "持续集成": {"ci", "continuous integration"},
            "持续部署": {"cd", "continuous deployment"},
            # 架构相关
            "设计模式": {"design pattern", "模式"},
            "架构": {"architecture", "体系结构"},
            "数据库": {"database", "db", "数据存储"},
            "缓存": {"cache", "缓冲"},
            # 学习相关
            "学习路径": {"学习路线", "成长路径", "learning path"},
            "最佳实践": {"best practice", "最佳方法"},
            "案例": {"case study", "实例", "例子"},
            "方法论": {"methodology", "方法", "框架"},
        }

        for key, synonyms in default_synonyms.items():
            self.synonyms[key] = synonyms
            for syn in synonyms:
                if syn not in self.synonyms:
                    self.synonyms[syn] = set()
                self.synonyms[syn].add(key)

    def expand(self, terms: list[str]) -> list[str]:
        """Expand terms with synonyms."""
        expanded = set(terms)
        for term in terms:
            if term in self.synonyms:
                expanded.update(self.synonyms[term])
        return list(expanded)

    def add_synonym(self, term: str, synonym: str) -> None:
        """Add a synonym pair."""
        if term not in self.synonyms:
            self.synonyms[term] = set()
        self.synonyms[term].add(synonym)

        if synonym not in self.synonyms:
            self.synonyms[synonym] = set()
        self.synonyms[synonym].add(term)
