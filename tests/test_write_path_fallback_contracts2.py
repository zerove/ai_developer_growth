"""写盘兜底路径后续契约: 无 fix 标志不跳过输出阶段 + 字面量替换空匹配行号。

自 test_write_path_fallback_contracts.py 拆出 (size ratchet)。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tools.scripts.rules_engine.models import Issue

pytestmark = pytest.mark.slow


class TestNoFixFlagMustNotSkipOutputStages:
    """不传 ``--fix`` 只应禁止写盘, **不得**跳过后续输出阶段。


    这是 ADR-072 gating 的直接连带缺陷, 也是本仓库第七类"假绿灯"形态:
    CLI **退出码为 0**, 看起来一切正常, 但 ``--json`` / ``--health-score``
    的输出被整段吞掉 —— 下游解析 JSON 的调用方会拿到空字符串。

    根因是 ``_apply_auto_fix`` 里有一个历史遗留的 ``return -1``
    "提前退出"信号, 而 ``main`` 把任何非 ``None`` 的返回值都当作
    "该退出了"。ADR-072 让**不传 ``--fix`` 也必须走 dry_run** 之后,
    只要 ``results`` 为空, 这个信号就必然被误触发。

    触发条件必须是 ``results`` 为空 —— 最可靠的构造是 ``--incremental``
    且文件未变化 (第二遍扫描时 ``results`` 就是空的)。
    """

    @staticmethod
    def _run(repo: Path, proj: Path, *extra: str) -> subprocess.CompletedProcess[str]:
        import sys

        return subprocess.run(
            [
                sys.executable,
                str(repo / "tools/scripts/validate_language_rules.py"),
                str(proj),
                "--lang",
                "python",
                *extra,
            ],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )

    def _prime_incremental_cache(self, repo: Path, proj: Path) -> None:
        """先跑一遍填充增量缓存, 使下一遍的 ``results`` 为空。"""
        proc = self._run(repo, proj, "--incremental")
        assert proc.returncode == 0, f"填充缓存失败:\n{proc.stdout}\n{proc.stderr}"

    def test_json_output_survives_missing_fix_flag(self, tmp_path: Path) -> None:
        """``--json`` + 不传 ``--fix``: JSON 必须仍然打印出来。"""
        repo = Path(__file__).resolve().parent.parent
        proj = tmp_path / "proj"
        proj.mkdir()
        (proj / "ok.py").write_text("x = 1\n", encoding="utf-8")
        self._prime_incremental_cache(repo, proj)

        proc = self._run(repo, proj, "--incremental", "--json")

        assert proc.returncode == 0, f"退出码应仍为 0:\n{proc.stdout}"
        assert '"results"' in proc.stdout, (
            "--json 输出被 auto-fix 阶段吞掉了。根因是 dry_run 同时激活了"
            "『不写盘』与『提前退出』两个语义（ADR-072 gating 的连带缺陷）。"
            f"实际输出:\n{proc.stdout}"
        )
        assert '"total_files": 0' in proc.stdout, f"JSON 内容不完整:\n{proc.stdout}"

    def test_health_score_survives_missing_fix_flag(self, tmp_path: Path) -> None:
        """``--health-score`` + 不传 ``--fix``: 分数必须仍然打印出来。"""
        repo = Path(__file__).resolve().parent.parent
        proj = tmp_path / "proj"
        proj.mkdir()
        (proj / "ok.py").write_text("x = 1\n", encoding="utf-8")
        self._prime_incremental_cache(repo, proj)

        proc = self._run(repo, proj, "--incremental", "--health-score")

        assert "Health Score" in proc.stdout, f"--health-score 输出被吞掉了:\n{proc.stdout}"

    def test_output_is_identical_with_and_without_fix_flag(self, tmp_path: Path) -> None:
        """``--fix`` 只应影响写盘, 不应影响**输出内容**。

        这是本组最直接的契约: 两种调用下 stdout 必须逐字节一致。
        若 gating 让"不写盘"顺带改变了输出, 差异就会暴露在这里。
        """
        repo = Path(__file__).resolve().parent.parent
        proj = tmp_path / "proj"
        proj.mkdir()
        (proj / "ok.py").write_text("x = 1\n", encoding="utf-8")
        self._prime_incremental_cache(repo, proj)

        without = self._run(repo, proj, "--incremental", "--json")
        with_fix = self._run(repo, proj, "--incremental", "--json", "--fix")

        assert without.returncode == with_fix.returncode, (
            f"--fix 改变了退出码: 不传={without.returncode} 传={with_fix.returncode}"
        )
        assert without.stdout == with_fix.stdout, (
            f"--fix 改变了输出内容 —— 它本应只影响写盘。\n不传 --fix:\n{without.stdout}\n\n传 --fix:\n{with_fix.stdout}"
        )

    def test_empty_results_no_longer_triggers_early_exit(self) -> None:
        """直接锁定 ``_apply_auto_fix`` 的返回值契约。

        它过去返回 ``-1`` 表示"提前退出"。该信号已被移除, 原因见类
        docstring。断言直接落在返回值上, 比端到端断言更早失败。
        """
        from tools.scripts.rules_engine.validators.cli import (
            _apply_auto_fix,
            _handle_auto_fix,
        )

        assert _apply_auto_fix([], dry_run=True) == 0, (
            "_apply_auto_fix 对空结果的 dry_run 调用不得再返回 -1 —— 该值是『提前退出』信号, 会让 main 吞掉后续输出阶段"
        )
        assert _handle_auto_fix([], dry_run=True) is None, (
            "_handle_auto_fix 必须返回 None 表示『继续』, 任何非 None 值都会让 main 提前 return 并跳过后续输出"
        )


class TestLiteralReplacementEmptyMatchText:
    """``_apply_literal_replacement`` 在 message 无冒号时**不得**改写该行。

    这是"写盘前语法自检"抓不到的一类损坏：``str.replace("", x)`` 把内容插到
    行首，产出的代码**语法合法但语义已错**，``ast.parse`` 不会报错。
    """

    def test_message_without_colon_leaves_line_untouched(self) -> None:
        from tools.scripts.fix_applier import _apply_literal_replacement

        line = 'x = "TODO"'
        assert _apply_literal_replacement(line, "DONE", "probe marker") == line, (
            "message 不含冒号时不得改写：str.replace('', x) 会把内容插入行首，产出语法合法但语义已错的代码"
        )

    def test_message_without_colon_makes_no_progress(self, tmp_path: Path) -> None:
        """端到端：这类 issue 不得产生任何写盘副作用。"""
        from tools.scripts.fix_applier import apply_fixes

        target = tmp_path / "s.py"
        target.write_text('x = "TODO"\n', encoding="utf-8")
        before = target.read_bytes()
        issue = Issue(
            rule_id="probe",
            line=1,
            message="probe marker",
            severity="warning",
            fix_replacement="DONE",
            category="style",
            file=str(target),
        )
        apply_fixes(target, [issue], dry_run=False)
        assert target.read_bytes() == before, "无法定位替换目标时却改写了文件"

    def test_message_with_colon_still_replaces(self) -> None:
        """健康对照：有冒号的 message 仍应正常替换（守卫不能过宽）。"""
        from tools.scripts.fix_applier import _apply_literal_replacement

        assert _apply_literal_replacement('x = "TODO"', "DONE", "remove marker: TODO") == 'x = "DONE"'


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-v"]))
