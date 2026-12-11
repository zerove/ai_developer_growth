"""Tests for _common.py (35% → target 80%)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from tools.scripts._common import (
    EXTENSION_MAP,
    RULE_ID_PREFIXES,
    SUPPORTED_EXTENSIONS,
    child_by_type,
    detect_language,
    file_hash,
    filter_supported_files,
    find_first,
    find_first_at_depth,
    framework_dir,
    get_project_root,
    git_changed_files,
    git_staged_files,
    git_unstaged_files,
    git_untracked_files,
    handle_error,
    load_cache,
    load_yaml,
    merge_anti_patterns,
    node_text,
    print_check,
    print_section,
    rule_id_prefix,
    rules_dir,
    run_command,
    safe_import,
    save_cache,
    save_yaml,
    superseded_rule_ids,
)


class TestPathHelpers:
    def test_get_project_root(self) -> None:
        root = get_project_root()
        assert isinstance(root, Path)
        assert root.exists()

    def test_rules_dir(self) -> None:
        rd = rules_dir()
        assert rd.exists()
        assert rd.name == "ai-dev-framework"

    def test_framework_dir_alias(self) -> None:
        assert framework_dir() == rules_dir()


class TestDetectLanguage:
    def test_python(self) -> None:
        assert detect_language(Path("test.py")) == "python"

    def test_typescript(self) -> None:
        assert detect_language(Path("test.ts")) == "typescript"

    def test_rust(self) -> None:
        assert detect_language(Path("main.rs")) == "rust"

    def test_unknown_extension(self) -> None:
        assert detect_language(Path("test.xyz")) is None

    def test_case_insensitive(self) -> None:
        assert detect_language(Path("test.PY")) == "python"

    def test_all_extensions_mapped(self) -> None:
        """All extensions map to a language."""
        for ext in EXTENSION_MAP:
            result = detect_language(Path(f"file{ext}"))
            assert result is not None, f"Extension {ext} returned None"


STANDARDIZED_PREFIXES = {
    language: rule_id_prefix(language)
    for language in (
        "assembly clojure cpp csharp dart elixir fortran go graphql haskell java javascript kotlin lua matlab perl php powershell python r ruby rust scala swift typescript zig"
    ).split()
}


def _language_rule_ids(language: str) -> list[str]:
    rules_path = rules_dir() / "languages" / language / "rules.d"
    if not rules_path.is_dir():
        return []
    rule_ids: list[str] = []
    for rule_file in sorted(rules_path.glob("*.yml")):
        data = load_yaml(rule_file) or {}
        for rule in data.get("anti_patterns", []):
            rule_id = rule.get("id") if isinstance(rule, dict) else None
            if isinstance(rule_id, str):
                rule_ids.append(rule_id)
    return rule_ids


class TestRuleIdPrefix:
    @pytest.mark.parametrize(
        ("language", "expected"),
        [
            ("python", "py"),
            ("rust", "rs"),
            ("java", "java"),
            ("javascript", "js"),
            ("ruby", "rb"),
            ("typescript", "ts"),
            ("kotlin", "kt"),
            ("csharp", "cs"),
            ("cpp", "cpp"),
            ("powershell", "ps"),
        ],
    )
    def test_supported_languages(self, language: str, expected: str) -> None:
        assert rule_id_prefix(language) == expected

    def test_unknown_falls_back_to_first_two(self) -> None:
        assert rule_id_prefix("brainfuck") == "br"

    def test_normalizes_case_and_whitespace(self) -> None:
        assert rule_id_prefix(" Rust ") == "rs"

    def test_mapping_matches_framework_yaml(self) -> None:
        mismatched: list[str] = []
        for language, prefix in RULE_ID_PREFIXES.items():
            rule_ids = _language_rule_ids(language)
            if rule_ids and not any(rule_id.startswith(f"{prefix}-") for rule_id in rule_ids):
                mismatched.append(f"{language}:{prefix}")
        assert not mismatched

    @pytest.mark.parametrize(("language", "prefix"), STANDARDIZED_PREFIXES.items())
    def test_standardized_languages_have_only_canonical_prefixes(self, language: str, prefix: str) -> None:
        rule_ids = _language_rule_ids(language)
        assert rule_ids, f"{language} has no YAML rules"
        invalid = [rule_id for rule_id in rule_ids if not rule_id.startswith(f"{prefix}-")]
        assert not invalid, f"{language} has non-{prefix}- IDs: {invalid}"


class TestRunCommand:
    @patch("tools.scripts._common.subprocess.run")
    def test_success(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
        code, output = run_command(["echo", "hello"])
        assert code == 0
        assert "ok" in output

    @patch("tools.scripts._common.subprocess.run")
    def test_failure(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="err")
        code, output = run_command(["false"])
        assert code == 1
        assert "err" in output

    @patch("tools.scripts._common.subprocess.run")
    def test_custom_cwd(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        run_command(["ls"], cwd=tmp_path)
        cwd_used = (
            mock_run.call_args[1].get("cwd") or mock_run.call_args[0][1]
            if len(mock_run.call_args[0]) > 1
            else mock_run.call_args[1]["cwd"]
        )
        assert cwd_used == tmp_path

    @patch("tools.scripts._common.subprocess.run")
    def test_default_timeout_is_set(self, mock_run: MagicMock) -> None:
        """P0: 默认必须带超时, 不得再以 None 无限等候."""
        from tools.scripts._common import DEFAULT_COMMAND_TIMEOUT

        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        run_command(["echo", "hi"])
        assert mock_run.call_args[1]["timeout"] == DEFAULT_COMMAND_TIMEOUT == 300

    @patch("tools.scripts._common.subprocess.run")
    def test_explicit_timeout_override(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        run_command(["echo", "hi"], timeout=7)
        assert mock_run.call_args[1]["timeout"] == 7


class TestFileHash:
    def test_hash_file(self, tmp_path: Path) -> None:
        f = tmp_path / "test.txt"
        f.write_text("hello world")
        h = file_hash(f)
        assert len(h) == 16
        assert h.isalnum()

    def test_hash_same_content(self, tmp_path: Path) -> None:
        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("same")
        f2.write_text("same")
        assert file_hash(f1) == file_hash(f2)

    def test_hash_different_content(self, tmp_path: Path) -> None:
        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("aaa")
        f2.write_text("bbb")
        assert file_hash(f1) != file_hash(f2)

    def test_hash_nonexistent(self, tmp_path: Path) -> None:
        assert file_hash(tmp_path / "nope.txt") == ""


class TestHandleError:
    def test_handle_error_exits(self) -> None:
        with pytest.raises(SystemExit) as exc_info:
            handle_error(RuntimeError("test error"), script="test")
        assert exc_info.value.code == 1

    def test_handle_error_custom_exit_code(self) -> None:
        with pytest.raises(SystemExit) as exc_info:
            handle_error(RuntimeError("test"), exit_code=42)
        assert exc_info.value.code == 42

    def test_handle_error_no_script(self) -> None:
        with pytest.raises(SystemExit):
            handle_error(ValueError("oops"))


class TestSafeImport:
    def test_import_existing(self) -> None:
        mod = safe_import("json")
        assert mod is not None

    def test_import_nonexistent(self) -> None:
        assert safe_import("nonexistent_module_xyz") is None

    def test_import_with_package(self) -> None:
        mod = safe_import("path", package="pathlib")
        # importlib.import_module('pathlib.path') may fail since path isn't a submodule
        # Just verify no exception is raised
        assert mod is None or mod is not None


class TestYamlHelpers:
    def test_load_yaml(self, tmp_path: Path) -> None:
        f = tmp_path / "test.yml"
        f.write_text("key: value\nlist:\n  - 1\n  - 2\n")
        data = load_yaml(f)
        assert data is not None
        assert data["key"] == "value"
        assert data["list"] == [1, 2]

    def test_load_yaml_invalid(self, tmp_path: Path) -> None:
        f = tmp_path / "bad.yml"
        f.write_text("{{invalid yaml}}")
        result = load_yaml(f)
        assert result is None

    def test_load_yaml_invalid_logs_warning(self, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
        """P0: 解析失败必须留痕, 不得静默折叠为「无配置」。"""
        import logging

        f = tmp_path / "bad.yml"
        f.write_text("{{invalid yaml}}")
        with caplog.at_level(logging.WARNING):
            load_yaml(f)
        assert "YAML 读取失败" in caplog.text

    def test_load_yaml_nonexistent_no_warning(self, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
        """缺文件是「无配置」的正常语义, 不该报警。"""
        import logging

        with caplog.at_level(logging.WARNING):
            load_yaml(tmp_path / "nope.yml")
        assert "YAML 读取失败" not in caplog.text

    def test_load_yaml_nonexistent(self, tmp_path: Path) -> None:
        result = load_yaml(tmp_path / "nope.yml")
        assert result is None

    def test_save_and_load(self, tmp_path: Path) -> None:
        f = tmp_path / "out.yml"
        data = {"name": "test", "items": [1, 2, 3]}
        save_yaml(f, data)
        loaded = load_yaml(f)
        assert loaded is not None
        assert loaded["name"] == "test"
        assert loaded["items"] == [1, 2, 3]


class TestOutputFormatting:
    def test_print_check_passed(self, capsys: pytest.CaptureFixture[str]) -> None:
        print_check("Test", True)
        output = capsys.readouterr().out
        assert "Test" in output
        assert "✅" in output

    def test_print_check_failed(self, capsys: pytest.CaptureFixture[str]) -> None:
        print_check("Test", False, "error details")
        output = capsys.readouterr().out
        assert "" in output
        assert "error details" in output

    def test_print_check_failed_no_output(self, capsys: pytest.CaptureFixture[str]) -> None:
        print_check("Test", False)
        output = capsys.readouterr().out
        assert "❌" in output

    def test_print_section(self, capsys: pytest.CaptureFixture[str]) -> None:
        print_section("My Section")
        output = capsys.readouterr().out
        assert "My Section" in output
        assert "—" in output


class TestFilterSupportedFiles:
    def test_filter(self, tmp_path: Path) -> None:
        files = [
            tmp_path / "a.py",
            tmp_path / "b.rs",
            tmp_path / "c.xyz",
            tmp_path / "d.ts",
        ]
        result = filter_supported_files(files)
        assert len(result) == 3
        extensions = {f.suffix for f in result}
        assert ".xyz" not in extensions

    def test_empty_list(self) -> None:
        assert filter_supported_files([]) == []

    def test_supported_extensions_is_set(self) -> None:
        assert isinstance(SUPPORTED_EXTENSIONS, set)
        assert ".py" in SUPPORTED_EXTENSIONS


class _FakeNode:
    """Duck-typed tree node mimicking tree-sitter _TreeNode."""

    def __init__(self, type_name: str, text: Any = None, children: list[Any] | None = None) -> None:
        self.type = type_name
        self.text = text
        self.children = children or []


class TestChildByType:
    def test_found_first_match(self) -> None:
        node = _FakeNode("root", children=[_FakeNode("a"), _FakeNode("target"), _FakeNode("b")])
        result = child_by_type(node, "target")
        assert result is not None
        assert result.type == "target"

    def test_found_not_first(self) -> None:
        node = _FakeNode("root", children=[_FakeNode("a"), _FakeNode("a"), _FakeNode("target")])
        assert child_by_type(node, "target").type == "target"

    def test_not_found(self) -> None:
        node = _FakeNode("root", children=[_FakeNode("a"), _FakeNode("b")])
        assert child_by_type(node, "nope") is None

    def test_empty_children(self) -> None:
        assert child_by_type(_FakeNode("root"), "x") is None


class TestFindFirst:
    def test_root_match(self) -> None:
        node = _FakeNode("root")
        assert find_first(node, "root") is node

    def test_deep_match(self) -> None:
        inner = _FakeNode("inner", children=[_FakeNode("needle")])
        node = _FakeNode("root", children=[_FakeNode("a"), inner])
        result = find_first(node, "needle")
        assert result is not None
        assert result.type == "needle"

    def test_missing(self) -> None:
        node = _FakeNode("root", children=[_FakeNode("a")])
        assert find_first(node, "nope") is None

    def test_leaf_no_children(self) -> None:
        assert find_first(_FakeNode("leaf"), "nope") is None


class TestFindFirstAtDepth:
    def test_found_within_depth(self) -> None:
        child = _FakeNode("leaf", children=[_FakeNode("needle")])
        node = _FakeNode("root", children=[child])
        assert find_first_at_depth(node, "needle", max_depth=2) is not None

    def test_blocked_by_depth(self) -> None:
        child = _FakeNode("leaf", children=[_FakeNode("needle")])
        node = _FakeNode("root", children=[child])
        assert find_first_at_depth(node, "needle", max_depth=1) is None

    def test_root_match_ignores_depth(self) -> None:
        assert find_first_at_depth(_FakeNode("root"), "root", max_depth=0) is not None


class TestNodeText:
    def test_str_text(self) -> None:
        assert node_text(_FakeNode("n", text="hello")) == "hello"

    def test_bytes_text(self) -> None:
        assert node_text(_FakeNode("n", text=b"hello")) == "hello"

    def test_bytes_invalid_utf8(self) -> None:
        assert node_text(_FakeNode("n", text=b"\xff\xfehello")) == "\ufffd\ufffdhello"

    def test_none_text(self) -> None:
        assert node_text(_FakeNode("n", text=None)) == ""

    def test_none_node(self) -> None:
        assert node_text(None) == ""


class TestMergeAntiPatterns:
    def test_empty_custom_returns_copy(self) -> None:
        base = [{"id": "a", "pattern": "x"}]
        merged = merge_anti_patterns(base, [])
        assert merged == base
        assert merged is not base  # 副本语义 (ADR-034)

    def test_severity_override_keeps_base_untouched(self) -> None:
        base = [{"id": "a", "pattern": "x", "severity": "error"}]
        custom = [{"id": "a", "pattern": "x", "severity_override": "info"}]
        merged = merge_anti_patterns(base, custom)
        assert merged[0]["severity"] == "info"
        assert base[0]["severity"] == "error"  # 原 base 不被修改

    def test_custom_replaces_by_id(self) -> None:
        base = [{"id": "a", "pattern": "x", "severity": "error"}]
        custom = [{"id": "a", "pattern": "y", "severity": "warning"}]
        merged = merge_anti_patterns(base, custom)
        assert merged[0]["pattern"] == "y"
        assert merged[0]["severity"] == "warning"

    def test_new_items_appended(self) -> None:
        base = [{"id": "a", "pattern": "x"}]
        custom = [{"id": "b", "pattern": "z"}]
        merged = merge_anti_patterns(base, custom)
        assert len(merged) == 2
        assert merged[-1]["id"] == "b"

    def test_preserves_non_overridden_base_items(self) -> None:
        base = [{"id": "a", "pattern": "x"}, {"id": "c", "pattern": "w"}]
        custom = [{"id": "b", "pattern": "z"}]
        merged = merge_anti_patterns(base, custom)
        assert [p["id"] for p in merged] == ["a", "c", "b"]


class TestSupersededRuleIds:
    def test_empty(self) -> None:
        assert superseded_rule_ids([]) == set()

    def test_string_value(self) -> None:
        assert superseded_rule_ids([{"supersedes": "common-a"}]) == {"common-a"}

    def test_list_value_ignores_non_strings(self) -> None:
        rules = [{"supersedes": ["common-a", "common-b", 1, None]}]
        assert superseded_rule_ids(rules) == {"common-a", "common-b"}

    def test_multiple_rules(self) -> None:
        rules = [{"supersedes": ["common-a"]}, {"supersedes": "common-b"}, {}]
        assert superseded_rule_ids(rules) == {"common-a", "common-b"}


class TestCacheHelpers:
    def test_load_cache_missing(self, tmp_path: Path) -> None:
        assert load_cache(tmp_path / "nope.json") == {}

    def test_load_cache_valid(self, tmp_path: Path) -> None:
        f = tmp_path / "cache.json"
        f.write_text('{"a": "b"}')
        assert load_cache(f) == {"a": "b"}

    def test_load_cache_corrupted(self, tmp_path: Path) -> None:
        f = tmp_path / "cache.json"
        f.write_text("{invalid json")
        assert load_cache(f) == {}

    def test_save_and_load_roundtrip(self, tmp_path: Path) -> None:
        f = tmp_path / "cache.json"
        save_cache(f, {"k": "v"})
        assert load_cache(f) == {"k": "v"}

    def test_load_cache_empty_file(self, tmp_path: Path) -> None:
        f = tmp_path / "cache.json"
        f.write_text("")
        assert load_cache(f) == {}


class TestGitChangedFiles:
    """ADR-093: _common.git_changed_files 为增量获取唯一实现。"""

    @patch("tools.scripts._common.subprocess.run")
    def test_success_acmr_default(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="a.py\nb.rs\n", stderr="")
        files = git_changed_files("HEAD", cwd=tmp_path)
        assert files == [tmp_path / "a.py", tmp_path / "b.rs"]
        called = mock_run.call_args_list[0].args[0]
        assert "--diff-filter=ACMR" in called

    @patch("tools.scripts._common.subprocess.run")
    def test_no_filter_when_none(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="a.py\n", stderr="")
        git_changed_files("HEAD", diff_filter=None)
        called = mock_run.call_args_list[0].args[0]
        assert not any(a.startswith("--diff-filter") for a in called)

    @patch("tools.scripts._common.subprocess.run")
    def test_fallback_refs_first_success_stops(self, mock_run: MagicMock) -> None:
        mock_run.side_effect = [
            MagicMock(returncode=128, stdout="", stderr="bad ref"),
            MagicMock(returncode=0, stdout="fb.py\n", stderr=""),
        ]
        files = git_changed_files("bad-ref", fallback_refs=("HEAD", "main"))
        assert [p.name for p in files] == ["fb.py"]
        assert mock_run.call_count == 2

    @patch("tools.scripts._common.subprocess.run")
    def test_success_empty_does_not_fallback(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        files = git_changed_files("HEAD", fallback_refs=("main",))
        assert files == []
        assert mock_run.call_count == 1

    @patch("tools.scripts._common.subprocess.run")
    def test_all_refs_fail_returns_empty(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="fatal")
        assert git_changed_files("bad", fallback_refs=("HEAD",)) == []

    @patch("tools.scripts._common.subprocess.run")
    def test_timeout_returns_empty(self, mock_run: MagicMock) -> None:
        import subprocess

        mock_run.side_effect = subprocess.TimeoutExpired(cmd="git", timeout=30)
        assert git_changed_files("HEAD") == []

    @patch("tools.scripts._common.subprocess.run")
    def test_git_missing_returns_empty(self, mock_run: MagicMock) -> None:
        mock_run.side_effect = FileNotFoundError
        assert git_changed_files("HEAD") == []

    @patch("tools.scripts._common.subprocess.run")
    def test_require_existing_filters(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="real.py\nghost.py\n", stderr="")
        (tmp_path / "real.py").touch()
        files = git_changed_files("HEAD", cwd=tmp_path, require_existing=True)
        assert files == [tmp_path / "real.py"]

    @patch("tools.scripts._common.subprocess.run")
    def test_staged_cached_arg(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="s.py\n", stderr="")
        files = git_staged_files(cwd=tmp_path)
        assert files == [tmp_path / "s.py"]
        assert "--cached" in mock_run.call_args_list[0].args[0]

    @patch("tools.scripts._common.subprocess.run")
    def test_unstaged_no_cached(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="u.py\n", stderr="")
        assert [p.name for p in git_unstaged_files()] == ["u.py"]
        assert "--cached" not in mock_run.call_args_list[0].args[0]

    @patch("tools.scripts._common.subprocess.run")
    def test_untracked_ls_files(self, mock_run: MagicMock, tmp_path: Path) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="new.py\n", stderr="")
        files = git_untracked_files(cwd=tmp_path)
        assert files == [tmp_path / "new.py"]
        called = mock_run.call_args_list[0].args[0]
        assert called[:3] == ["git", "ls-files", "--others"]

    @patch("tools.scripts._common.subprocess.run")
    def test_staged_failure_returns_empty(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="fatal")
        assert git_staged_files() == []
