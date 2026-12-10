"""测试 .jcode/scripts/hooks_runner.py（jcode hook 执行引擎）。

注意命名坑：本仓库有两个 hooks_runner.py。
- tools/scripts/hooks_runner.py  -> 由 tests/test_hooks_runner.py 覆盖
- .jcode/scripts/hooks_runner.py  -> 本文件覆盖，此前 0%

实测 .jcode/scripts 整体覆盖率仅 44%，其中本文件 0%：它承载全部 26 个
on_commit / on_pr / on_merge / scheduled hook 的分发，坏了门禁会静默失效。

隔离要求（每个测试都必须遵守）:
- get_project_root -> tmp_path：避免读写真实仓库 hooks.json
- subprocess.run   -> 打桩：run_event_hooks 会真实执行 `git add`
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import acquire_repo_read_lock  # noqa: E402

_SCRIPTS = Path(__file__).resolve().parent.parent / ".jcode" / "scripts"


def _read_real_hooks_json() -> dict:
    """在跨进程共享读锁下读取**真实**受控的 .jcode/hooks.json。

    必须走这个助手而非直接 read_text: 该文件正被
    test_check_hooks_json_integrity.FailOpenDetectorTest 真改写, 无锁时
    会在写者持有 canary 的窗口里读到半截 JSON 而报 JSONDecodeError
    (ADR-073, 实测 -n 8 下偶发)。
    """
    with acquire_repo_read_lock():
        raw = (_SCRIPTS.parent / "hooks.json").read_text(encoding="utf-8")
    return json.loads(raw)


def _load(alias: str):
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    spec = importlib.util.spec_from_file_location(alias, _SCRIPTS / "hooks_runner.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def hr():
    return _load("jcode_hooks_engine")


@pytest.fixture
def isolated(hr, tmp_path: Path):
    """把所有副作用面重定向到 tmp_path，并禁止真实子进程。"""
    with (
        patch.object(hr, "get_project_root", return_value=tmp_path),
        patch.object(hr.subprocess, "run") as run,
    ):
        run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        yield hr, run


def _write_config(root: Path, hooks: dict) -> None:
    (root / ".jcode").mkdir(parents=True, exist_ok=True)
    (root / ".jcode" / "hooks.json").write_text(json.dumps({"hooks": hooks}, ensure_ascii=False), encoding="utf-8")


def _git_calls(run: MagicMock) -> list[list[str]]:
    return [c[0][0] for c in run.call_args_list if c[0] and c[0][0] and c[0][0][0] == "git"]


# ── files_match_condition（纯逻辑） ─────────────────────────────────


class TestFilesMatchCondition:
    def test_no_condition_always_matches(self, hr) -> None:
        assert hr.files_match_condition(["a.py"], "") is True
        assert hr.files_match_condition(None, "") is True

    def test_unparseable_condition_defaults_to_match(self, hr) -> None:
        """契约变更（既定方案）：无法解析的条件不再放行。"""
        assert hr.files_match_condition(["a.py"], "some_unknown('x')") is False

    @pytest.mark.parametrize(
        ("files", "expected"),
        [
            (["docs/efficiency/ai-sdlc.md"], True),
            (["tools/scripts/x.py"], False),
            ([], False),
            (None, False),
        ],
    )
    def test_substring_condition(self, hr, files, expected: bool) -> None:
        assert hr.files_match_condition(files, "files_contain('docs/efficiency/ai-')") is expected

    def test_glob_pattern(self, hr) -> None:
        cond = "files_contain('*.py')"
        assert hr.files_match_condition(["a/b.py"], cond) is True
        assert hr.files_match_condition(["a/b.md"], cond) is False

    def test_doublestar_glob_matches_direct_children(self, hr) -> None:
        """** 必须能匹配零段路径——否则 tools/scripts/**/*.py 漏掉直接子文件。"""
        cond = "files_contain('tools/scripts/**/*.py')"
        assert hr.files_match_condition(["tools/scripts/foo.py"], cond) is True
        assert hr.files_match_condition(["tools/scripts/hooks/x.py"], cond) is True

    def test_doublestar_glob_examples(self, hr) -> None:
        cond = "files_contain('examples/**/*.py')"
        assert hr.files_match_condition(["examples/a.py"], cond) is True
        assert hr.files_match_condition(["examples/scripts/b.py"], cond) is True

    def test_doublestar_glob_non_matching_sibling(self, hr) -> None:
        cond = "files_contain('tools/scripts/**/*.py')"
        assert hr.files_match_condition(["tools/other/foo.py"], cond) is False
        assert hr.files_match_condition(["tools/scripts/foo.txt"], cond) is False

    def test_pr_label_from_env(self, hr, monkeypatch) -> None:
        """JCODE_PR_LABELS 设置且标签命中 -> term True。"""
        monkeypatch.setenv("JCODE_PR_LABELS", "design, bug")
        assert hr.files_match_condition(["a.py"], "pr_label('design')") is True

    def test_pr_label_missing_env_is_false(self, hr, monkeypatch) -> None:
        """环境变量缺失 -> pr_label term 为 False（fail-closed）。"""
        monkeypatch.delenv("JCODE_PR_LABELS", raising=False)
        assert hr.files_match_condition(["a.py"], "pr_label('design')") is False

    def test_pr_label_mixed_condition_files_miss_label_set(self, hr, monkeypatch) -> None:
        """files 未命中但 label 命中 -> 整体 True（OR 语义）。"""
        monkeypatch.setenv("JCODE_PR_LABELS", "design")
        assert hr.files_match_condition(["a.py"], "files_contain('docs/') || pr_label('design')") is True

    def test_pr_label_mixed_condition_files_miss_label_unset(self, hr, monkeypatch) -> None:
        monkeypatch.delenv("JCODE_PR_LABELS", raising=False)
        assert hr.files_match_condition(["a.py"], "files_contain('docs/') || pr_label('design')") is False

    def test_pr_label_mixed_condition_files_hit_regardless_of_env(self, hr, monkeypatch) -> None:
        """files 命中 -> True，与 label 环境无关。"""
        monkeypatch.delenv("JCODE_PR_LABELS", raising=False)
        assert hr.files_match_condition(["docs/x.md"], "files_contain('docs/') || pr_label('design')") is True
        monkeypatch.setenv("JCODE_PR_LABELS", "design")
        assert hr.files_match_condition(["docs/x.md"], "files_contain('docs/') || pr_label('design')") is True

    def test_multiple_patterns_are_or(self, hr) -> None:
        cond = "files_contain('.adg/rules.yml') || files_contain('.jcode/hooks.json')"
        assert hr.files_match_condition([".jcode/hooks.json"], cond) is True
        assert hr.files_match_condition(["unrelated.txt"], cond) is False

    def test_on_pr_design_paths_actually_exist(self, hr) -> None:
        """hooks.json 的设计类触发路径必须是仓库中真实存在的目录。

        此前条件写 ``design/`` / ``spec/`` (不存在), 导致设计评审 hook
        永不命中 (优化方案 P0)。此处双向锁定: 每条触发路径在仓库中
        存在, 且条件路径集中在真实设计目录下时命中。
        """
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        config = _read_real_hooks_json()  # 受控文件必须走带锁助手 (ADR-073)
        hook = next(h for h in config["hooks"]["on_pr"] if h.get("name") == "multi-agent-design")
        cond = hook["condition"]
        for prefix in ("docs/specs/", "docs/architecture/", "docs/agent-dev/", "agents/"):
            assert (root / prefix).is_dir(), f"hooks.json 触发路径不存在: {prefix}"
            assert hr.files_match_condition([prefix + "x.md"], cond) is True, prefix
        assert hr.files_match_condition(["tools/scripts/x.py"], cond) is False

    def test_empty_list_is_no_match(self, hr) -> None:
        """记录当前语义：空列表 = 不匹配（配合 main() 的显式报错关闭 fail-open）。"""
        assert hr.files_match_condition([], "files_contain('x')") is False


# ── run_hook ────────────────────────────────────────────────────────


class TestRunHook:
    def test_condition_mismatch_skips_and_succeeds(self, isolated, capsys) -> None:
        hr, run = isolated
        hook = {"name": "h", "condition": "files_contain('docs/')", "command": "true"}
        assert hr.run_hook(hook, ["a.py"]) is True
        run.assert_not_called()
        assert "跳过" in capsys.readouterr().out

    def test_command_uses_argv_not_shell(self, isolated) -> None:
        """必须走 shlex.split（argv 列表），不得 shell=True。"""
        hr, run = isolated
        hr.run_hook({"name": "h", "command": "python -c 'print(1)'"}, None)
        args, kwargs = run.call_args
        assert isinstance(args[0], list)
        assert kwargs.get("shell") is None

    def test_nonzero_returncode_is_failure(self, isolated) -> None:
        hr, run = isolated
        run.return_value = MagicMock(returncode=1, stdout="out", stderr="err")
        assert hr.run_hook({"name": "h", "command": "false"}, None) is False

    def test_zero_returncode_is_success(self, isolated) -> None:
        hr, run = isolated
        run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        assert hr.run_hook({"name": "h", "command": "true"}, None) is True

    def test_missing_skill_script_fails(self, isolated, capsys) -> None:
        """脚本不存在必须失败，不能静默跳过。"""
        hr, run = isolated
        assert hr.run_hook({"name": "h", "skill": "nope", "action": "scan"}, None) is False
        assert "未找到 skill 脚本" in capsys.readouterr().out
        run.assert_not_called()

    def test_skill_path_passes_action(self, isolated, tmp_path: Path) -> None:
        hr, run = isolated
        script = tmp_path / ".jcode" / "scripts" / "demo.py"
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("print('x')", encoding="utf-8")
        hr.run_hook({"name": "h", "skill": "demo", "action": "scan"}, None)
        assert run.call_args[0][0][-1] == "scan"


# ── run_event_hooks ─────────────────────────────────────────────────


class TestRunEventHooks:
    def test_event_without_hooks_returns_zero(self, isolated, capsys) -> None:
        hr, run = isolated
        _write_config(hr.get_project_root(), {"on_commit": []})
        assert hr.run_event_hooks("on_commit", None) == 0
        assert "无 hooks 配置" in capsys.readouterr().out
        run.assert_not_called()

    def test_disabled_hook_is_skipped(self, isolated) -> None:
        hr, run = isolated
        _write_config(hr.get_project_root(), {"on_commit": [{"name": "off", "command": "x", "enabled": False}]})
        assert hr.run_event_hooks("on_commit", None) == 0
        run.assert_not_called()

    def test_failures_are_counted(self, isolated) -> None:
        hr, run = isolated
        run.return_value = MagicMock(returncode=1, stdout="", stderr="")
        _write_config(
            hr.get_project_root(),
            {"on_commit": [{"name": "a", "command": "x"}, {"name": "b", "command": "y"}]},
        )
        assert hr.run_event_hooks("on_commit", None) == 2

    def test_no_git_add_when_targets_absent(self, isolated) -> None:
        hr, run = isolated
        _write_config(hr.get_project_root(), {"on_commit": [{"name": "a", "command": "x"}]})
        hr.run_event_hooks("on_commit", None)
        assert _git_calls(run) == [], f"目标文件不存在时不应调用 git: {_git_calls(run)}"

    def test_auto_stage_only_on_commit(self, isolated, tmp_path: Path) -> None:
        hr, run = isolated
        (tmp_path / "CONTEXT.md").write_text("x", encoding="utf-8")
        _write_config(hr.get_project_root(), {"on_merge": [{"name": "a", "command": "x"}]})
        hr.run_event_hooks("on_merge", None)
        assert _git_calls(run) == [], f"非 on_commit 事件不应触发 git: {_git_calls(run)}"

    def test_auto_stage_runs_git_add_for_baseline_on_commit(self, isolated, tmp_path: Path) -> None:
        """提交钩子不得自动暂存 CONTEXT.md/ADR.md，但应暂存被钩子合法更新的 baseline。"""
        hr, run = isolated
        baseline = tmp_path / ".jcode" / "baseline.json"
        baseline.parent.mkdir(parents=True, exist_ok=True)
        baseline.write_text("{}", encoding="utf-8")
        run.side_effect = [
            MagicMock(returncode=0, stdout="", stderr=""),  # hook command
            MagicMock(returncode=1, stdout="", stderr=""),  # git diff --quiet baseline (modified)
            MagicMock(returncode=0, stdout="", stderr=""),  # git add baseline
        ]
        _write_config(hr.get_project_root(), {"on_commit": [{"name": "a", "command": "x"}]})
        hr.run_event_hooks("on_commit", None)
        git_calls = _git_calls(run)
        assert any(c[:2] == ["git", "add"] for c in git_calls), git_calls
        add_calls = [c for c in git_calls if c[:2] == ["git", "add"]]
        staged = " ".join(" ".join(c) for c in add_calls)
        assert ".jcode/baseline.json" in staged
        assert "CONTEXT.md" not in staged and "ADR.md" not in staged

    def test_no_auto_stage_for_context_docs_on_commit(self, isolated, tmp_path: Path) -> None:
        """CONTEXT.md/ADR.md 由显式同步维护，提交钩子不应静默暂存其改动。"""
        hr, run = isolated
        (tmp_path / "CONTEXT.md").write_text("x", encoding="utf-8")
        (tmp_path / "ADR.md").write_text("x", encoding="utf-8")
        run.side_effect = [MagicMock(returncode=0, stdout="", stderr="")]
        _write_config(hr.get_project_root(), {"on_commit": [{"name": "a", "command": "x"}]})
        hr.run_event_hooks("on_commit", None)
        assert _git_calls(run) == [], f"CONTEXT/ADR 不应触发 git 暂存: {_git_calls(run)}"

    def test_scheduled_delegates_to_dispatch(self, isolated) -> None:
        """scheduled 事件统一委托 scheduled_dispatch (优化方案 P0):

        不再无视 schedule 字段遍历全部条目; 只应发出一次对
        scheduled_dispatch.py --due-now 的子进程调用。
        """
        hr, run = isolated
        run.return_value = MagicMock(returncode=2, stdout="[dispatch] ok", stderr="")
        failed = hr.run_event_hooks("scheduled", None)
        calls = [c[0][0] for c in run.call_args_list]
        assert len(calls) == 1, calls
        cmd = calls[0]
        assert "scheduled_dispatch.py" in " ".join(str(x) for x in cmd), cmd
        assert "--due-now" in cmd, cmd
        assert failed == 2


# ── load_hooks_config ───────────────────────────────────────────────


class TestLoadHooksConfig:
    def test_missing_config_exits(self, isolated, capsys) -> None:
        hr, _ = isolated
        with pytest.raises(SystemExit) as exc:
            hr.load_hooks_config()
        assert exc.value.code == 1
        assert "未找到 hooks 配置" in capsys.readouterr().out

    def test_valid_config_parsed(self, isolated) -> None:
        hr, _ = isolated
        _write_config(hr.get_project_root(), {"on_commit": [{"name": "a"}]})
        assert hr.load_hooks_config()["hooks"]["on_commit"][0]["name"] == "a"


# ── main：--files fail-open 回归防护 ─────────────────────────────────


class TestMainFilesParsing:
    def test_files_with_no_values_fails_closed(self, isolated, capsys) -> None:
        """回归防护：空 --files 曾使 10 个条件型 hook 全被跳过却仍报成功。"""
        hr, _ = isolated
        _write_config(hr.get_project_root(), {"on_commit": []})
        with patch.object(sys, "argv", ["hooks_runner.py", "on_commit", "--files"]):
            with pytest.raises(SystemExit) as exc:
                hr.main()
        assert exc.value.code == 1
        assert "--files" in capsys.readouterr().out

    def test_files_followed_by_flag_fails_closed(self, isolated) -> None:
        hr, _ = isolated
        with patch.object(sys, "argv", ["hooks_runner.py", "on_commit", "--files", "--verbose"]):
            with pytest.raises(SystemExit) as exc:
                hr.main()
        assert exc.value.code == 1

    def test_files_values_reach_condition_matching(self, isolated) -> None:
        hr, run = isolated
        seen: list = []
        _write_config(
            hr.get_project_root(),
            {"on_commit": [{"name": "a", "command": "x", "condition": "files_contain('*.md')"}]},
        )

        def spy(hook, changed_files=None):
            seen.append(changed_files)
            return True

        with patch.object(hr, "run_hook", side_effect=spy):
            with patch.object(sys, "argv", ["hooks_runner.py", "on_commit", "--files", "a.md"]):
                hr.main()
        assert seen == [["a.md"]]

    def test_no_arguments_exits(self, isolated) -> None:
        hr, _ = isolated
        with patch.object(sys, "argv", ["hooks_runner.py"]):
            with pytest.raises(SystemExit) as exc:
                hr.main()
        assert exc.value.code == 1

    def test_unknown_event_exits(self, isolated, capsys) -> None:
        hr, _ = isolated
        with patch.object(sys, "argv", ["hooks_runner.py", "on_bogus"]):
            with pytest.raises(SystemExit) as exc:
                hr.main()
        assert exc.value.code == 1
        assert "on_bogus" in capsys.readouterr().out

    def test_list_exits_zero(self, isolated, capsys) -> None:
        hr, _ = isolated
        _write_config(hr.get_project_root(), {"on_commit": [{"name": "a", "command": "x"}]})
        with patch.object(sys, "argv", ["hooks_runner.py", "list"]):
            with pytest.raises(SystemExit) as exc:
                hr.main()
        assert exc.value.code == 0
        assert "on_commit" in capsys.readouterr().out

    def test_list_shows_condition(self, isolated, capsys) -> None:
        hr, _ = isolated
        _write_config(
            hr.get_project_root(),
            {"on_commit": [{"name": "a", "command": "x", "condition": "files_contain('*.md')"}]},
        )
        hr.list_hooks(config_loader=hr.load_hooks_config)
        assert "files_contain('*.md')" in capsys.readouterr().out

    def test_list_shows_disabled_marker(self, isolated, capsys) -> None:
        hr, _ = isolated
        _write_config(
            hr.get_project_root(),
            {"on_commit": [{"name": "a", "command": "x", "enabled": False}]},
        )
        hr.list_hooks(config_loader=hr.load_hooks_config)
        assert "⏸️" in capsys.readouterr().out


# ── 与真实仓库配置的一致性 ──────────────────────────────────────────


class TestRealConfigConsistency:
    """用真实 hooks.json 校验分发契约，防止配置与引擎漂移。

    跨进程共享读锁 (ADR-073): 本类只**读**受控的 .jcode/hooks.json,
    但同文件正被 test_check_hooks_json_integrity.FailOpenDetectorTest 真改写。
    无锁时会在写者持有 canary 的窗口里读到半截 JSON 而报 JSONDecodeError。
    """

    def test_all_condition_forms_are_parseable(self, hr) -> None:
        config = _read_real_hooks_json()
        term_re = re.compile(r"(\w+)\('([^']*)'\)")
        for event, hooks in config["hooks"].items():
            for hook in hooks:
                cond = hook.get("condition", "")
                if not cond:
                    continue
                terms = [t.strip() for t in cond.split("||")]
                for t in terms:
                    if not t:
                        continue
                    m = term_re.fullmatch(t)
                    assert m is not None, f"{event}/{hook['name']} 条件无法解析: {cond}"
                    func_name = m.group(1)
                    assert func_name in ("files_contain", "pr_label"), (
                        f"{event}/{hook['name']} 未知条件函数: {func_name} in {cond}"
                    )

    def test_every_hook_has_name(self, hr) -> None:
        config = _read_real_hooks_json()
        for event, hooks in config["hooks"].items():
            for hook in hooks:
                assert "name" in hook, f"{event} 存在无 name 的 hook"

    def test_every_hook_has_skill_or_command(self, hr) -> None:
        config = _read_real_hooks_json()
        for event, hooks in config["hooks"].items():
            for hook in hooks:
                assert hook.get("command") or hook.get("skill"), (
                    f"{event}/{hook['name']} 既无 command 也无 skill，引擎无法执行"
                )

    def test_referenced_skill_scripts_exist(self, hr) -> None:
        config = _read_real_hooks_json()
        missing = []
        for hooks in config["hooks"].values():
            for hook in hooks:
                skill = hook.get("skill")
                if skill and not hook.get("command"):
                    if not (_SCRIPTS / f"{skill}.py").exists():
                        missing.append(f"{hook['name']} -> {skill}.py")
        assert not missing, f"hooks.json 引用了不存在的脚本: {missing}"
