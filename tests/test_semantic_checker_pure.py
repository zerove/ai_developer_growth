"""Tests for tools.scripts.rules_engine.semantic_checker (Phase 33a-1).

覆盖 3 个纯函数 (估时 5 min, 5 min 子任务):
- _check_from_import: from X import Y 中 Y 是否使用
- _check_module_import: import X 中 X.short 是否使用
- ImportGraph.add_edge: 加边 + 反向边同步

详见 ADR-036 Phase 33 子任务分解 + ADR-039 (本次)。
"""

from __future__ import annotations

from pathlib import Path

from tools.scripts.rules_engine.ast_nodes import ImportInfo
from tools.scripts.rules_engine.semantic_checker import (
    ImportGraph,
    SemanticChecker,
    SemanticIssue,
    _check_from_import,
    _check_module_import,
)


def make_import(
    module: str = "os",
    names: list[str] | None = None,
    line: int = 1,
    is_from: bool = False,
    level: int = 0,
) -> ImportInfo:
    """ImportInfo 工厂函数 (避免每个测试重复构造)。"""
    return ImportInfo(module=module, names=names or [], line=line, is_from=is_from, level=level)


class TestCheckFromImport:
    """_check_from_import(): from X import Y 中 Y 是否使用。"""

    def test_unused_name_emits_issue(self) -> None:
        """from X import Y 但 Y 不在 content → 添加 unused-import issue。"""
        imp = make_import(module="os", names=["path"], is_from=True)
        issues: list[SemanticIssue] = []
        content = "import sys\nx = 1\n"  # 无 'path'
        _check_from_import("f.py", imp, content, issues)
        assert len(issues) == 1
        assert issues[0].rule_id == "unused-import"
        assert "path" in issues[0].message
        assert "os" in issues[0].message

    def test_used_name_no_issue(self) -> None:
        """from X import Y 且 Y 在 content 出现多次 → 不发 issue。"""
        imp = make_import(module="os", names=["path"], is_from=True)
        issues: list[SemanticIssue] = []
        # 'path' 出现 2 次 (1 import + 1 usage) → count > 1
        content = "from os import path\npath.join('a', 'b')\n"
        _check_from_import("f.py", imp, content, issues)
        assert issues == []

    def test_empty_names_no_issue(self) -> None:
        """names 为空 (例如 from X import *) → 不发 issue (早期 return)。"""
        imp = make_import(module="os", names=[], is_from=True)
        issues: list[SemanticIssue] = []
        _check_from_import("f.py", imp, "any content", issues)
        assert issues == []

    def test_multiple_names_mixed_usage(self) -> None:
        """from X import A, B, C 中部分使用部分未使用 → 只发未使用的 issue。"""
        imp = make_import(module="os", names=["path", "sys"], is_from=True)
        issues: list[SemanticIssue] = []
        # path 用了, sys 没用
        content = "from os import path, sys\npath.join('a', 'b')\n"
        _check_from_import("f.py", imp, content, issues)
        assert len(issues) == 1
        assert "sys" in issues[0].message


class TestCheckModuleImport:
    """_check_module_import(): import X 中 X.short 是否使用。"""

    def test_unused_module_emits_issue(self) -> None:
        """import X 但 X.short 不在 content → 添加 unused-import issue。"""
        imp = make_import(module="os.path", names=[], is_from=False)
        issues: list[SemanticIssue] = []
        content = "import sys\nx = 1\n"  # 无 'path'
        _check_module_import("f.py", imp, content, issues)
        assert len(issues) == 1
        assert issues[0].rule_id == "unused-import"
        assert "os.path" in issues[0].message

    def test_used_module_no_issue(self) -> None:
        """import X 且 X.short 在 content 出现多次 → 不发 issue。"""
        imp = make_import(module="os.path", names=[], is_from=False)
        issues: list[SemanticIssue] = []
        # 'path' 出现 2 次 (1 import + 1 usage)
        content = "import os.path\npath.join('a', 'b')\n"
        _check_module_import("f.py", imp, content, issues)
        assert issues == []

    def test_empty_module_no_issue(self) -> None:
        """module 为空 (理论上不会发生) → 早期 return 不发 issue。"""
        imp = make_import(module="", names=[], is_from=False)
        issues: list[SemanticIssue] = []
        _check_module_import("f.py", imp, "any content", issues)
        assert issues == []

    def test_nested_module_uses_last_segment(self) -> None:
        """import a.b.c 只检查 'c' (短名)。"""
        imp = make_import(module="a.b.c", names=[], is_from=False)
        issues: list[SemanticIssue] = []
        # 'a' 和 'b' 没用, 只 'c' 用了
        content = "import a.b.c\nc.do_something()\n"
        _check_module_import("f.py", imp, content, issues)
        assert issues == []


class TestImportGraphAddEdge:
    """ImportGraph.add_edge(): 加边 + 反向边 + nodes 同步。"""

    def test_add_edge_basic(self) -> None:
        """A → B 加边后: nodes 含 A + B, edges[A] 含 B, reverse_edges[B] 含 A。"""
        g = ImportGraph()
        g.add_edge("a.py", "b.py")
        assert "a.py" in g.nodes
        assert "b.py" in g.nodes
        assert "b.py" in g.edges["a.py"]
        assert "a.py" in g.reverse_edges["b.py"]

    def test_add_edge_bidirectional(self) -> None:
        """A ↔ B 互为依赖 (实际是 2 条边, 不是 1 条双向)。"""
        g = ImportGraph()
        g.add_edge("a.py", "b.py")
        g.add_edge("b.py", "a.py")
        # 两个方向都有
        assert "b.py" in g.edges["a.py"]
        assert "a.py" in g.edges["b.py"]

    def test_add_edge_duplicate(self) -> None:
        """重复加同一条边 → set 自动去重, 不应异常。"""
        g = ImportGraph()
        g.add_edge("a.py", "b.py")
        g.add_edge("a.py", "b.py")
        assert len(g.edges["a.py"]) == 1
        assert len(g.reverse_edges["b.py"]) == 1

    def test_add_edge_chained(self) -> None:
        """A → B → C 链式依赖。"""
        g = ImportGraph()
        g.add_edge("a.py", "b.py")
        g.add_edge("b.py", "c.py")
        assert g.edges["a.py"] == {"b.py"}
        assert g.edges["b.py"] == {"c.py"}
        # reverse: C ← B ← A
        assert "b.py" in g.reverse_edges["c.py"]
        assert "a.py" in g.reverse_edges["b.py"]


class TestParseSingleFileErrorNodes:
    """_parse_single_file: error_nodes 转 parse-error issue + 读失败兜底。

    此前这两条分支无用例覆盖（模块覆盖率报告中 232、246-247 行长期未命中）：
    解析器产出 error_nodes 时应逐条转成 error 级 issue，内容读取失败时
    应回退 content=None 而非抛异常。
    """

    def test_error_nodes_become_parse_error_issues(self, tmp_path: Path) -> None:
        # 注: 纯语法残缺（如 `def broken(:`）会被 ASTParser 宽容解析为正常节点,
        # 不产出 error_nodes; 含不可解析字符的行才真实触发该分支（实测）。
        from tools.scripts.rules_engine.ast_parser import get_parser

        target = tmp_path / "bad.py"
        target.write_bytes(b"a = \x01\x02\n")
        checker = SemanticChecker()
        issues, ast_result, rel_path, _content = checker._parse_single_file(target, tmp_path)
        assert ast_result is not None
        assert rel_path == "bad.py"
        assert ast_result.error_nodes, "不可解析行应产出 error_nodes"
        assert len(issues) == len(ast_result.error_nodes)
        assert all(i.rule_id == "parse-error" for i in issues)
        assert all(i.severity == "error" for i in issues)
        # 解析器本身可达性冒烟：get_parser 返回非空（既有用例同款契约）
        assert get_parser() is not None

    def test_read_failure_falls_back_to_none_content(self, tmp_path: Path, monkeypatch) -> None:
        # 实测发现: Path.read_text 被打桩为抛 OSError 时, 解析器内部读文件
        # 同样失败并返回 None, _parse_single_file 在到达内容读取兜底前即返回
        # ([], None, "", None) —— 故 246-247 行的 content=None 兜底在当前调用链
        # 下不可达（仅当 parse_file 成功但二次读取失败时才触发, 如并发删除）。
        # 本用例锁定真实可达行为: 读失败不抛异常, 四元组安全回退。
        target = tmp_path / "ok.py"
        target.write_text("x = 1\n", encoding="utf-8")
        checker = SemanticChecker()
        original = Path.read_text

        def raising_read_text(self_path: Path, *args, **kwargs):  # noqa: ANN001, ANN202
            if self_path == target:
                raise OSError("simulated read failure")
            return original(self_path, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", raising_read_text)
        issues, ast_result, rel_path, content = checker._parse_single_file(target, tmp_path)
        assert issues == []
        assert ast_result is None
        assert rel_path == ""
        assert content is None


class TestFindUnusedImportsBranches:
    """find_unused_imports 两条分发分支各一条端到端用例。

    覆盖率报告中 90->87、167->164、170->164 为部分分支未命中：
    from-import 且 names 为空时应跳过、module-import 且 module 为空时应跳过。
    """

    def test_from_import_without_names_skipped(self) -> None:
        graph = ImportGraph()
        imp = make_import(module="os", names=[], is_from=True)
        issues = graph.find_unused_imports({"f.py": [imp]}, {"f.py": "x = 1\n"})
        assert issues == []

    def test_module_import_without_module_skipped(self) -> None:
        graph = ImportGraph()
        imp = make_import(module="", names=["thing"], is_from=False)
        issues = graph.find_unused_imports({"f.py": [imp]}, {"f.py": "x = 1\n"})
        assert issues == []
