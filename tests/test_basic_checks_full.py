"""Tests for basic_checks hook module."""

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from tools.scripts._secret_scanner_finding import SecretFinding as _SecretFinding
from tools.scripts._secret_scanner_result import SecretScanResult as _SecretScanResult
from tools.scripts.hooks.basic_checks import (
    BASIC_CHECKS,
    CODE_EXTENSIONS,
    INCREMENTAL_EXTENSIONS,
    _run_subprocess,
    run_format_check,
    run_format_files,
    run_lint,
    run_lint_files,
    run_security,
    run_tests,
    run_typecheck,
)


class TestConstants:
    """Tests for constants."""

    def test_code_extensions_is_frozenset(self):
        """Test CODE_EXTENSIONS is a frozenset."""
        assert isinstance(CODE_EXTENSIONS, frozenset)
        assert ".py" in CODE_EXTENSIONS
        assert ".js" in CODE_EXTENSIONS
        assert ".rs" in CODE_EXTENSIONS

    def test_incremental_extensions_is_frozenset(self):
        """Test INCREMENTAL_EXTENSIONS is a frozenset."""
        assert isinstance(INCREMENTAL_EXTENSIONS, frozenset)
        assert ".py" in INCREMENTAL_EXTENSIONS
        assert ".ts" in INCREMENTAL_EXTENSIONS

    def test_incremental_subset_of_code(self):
        """Test INCREMENTAL_EXTENSIONS is subset of CODE_EXTENSIONS."""
        assert INCREMENTAL_EXTENSIONS.issubset(CODE_EXTENSIONS)

    def test_python_in_both(self):
        """Test Python is in both extension sets."""
        assert ".py" in CODE_EXTENSIONS
        assert ".py" in INCREMENTAL_EXTENSIONS

    def test_basic_checks_registry(self):
        """Test BASIC_CHECKS registry contains expected checks."""
        assert "lint" in BASIC_CHECKS
        assert "format" in BASIC_CHECKS
        assert "typecheck" in BASIC_CHECKS
        assert "test" in BASIC_CHECKS
        assert "security" in BASIC_CHECKS
        assert callable(BASIC_CHECKS["lint"])
        assert callable(BASIC_CHECKS["format"])
        assert callable(BASIC_CHECKS["typecheck"])
        assert callable(BASIC_CHECKS["test"])
        assert callable(BASIC_CHECKS["security"])


class TestRunSubprocess:
    """Tests for _run_subprocess function."""

    @patch("tools.scripts.hooks.basic_checks.subprocess.run")
    def test_success(self, mock_run):
        """Test successful subprocess run."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="success output",
            stderr="",
        )
        passed, output = _run_subprocess(["echo", "test"], timeout=10, description="Test")
        assert passed is True
        assert "success output" in output

    @patch("tools.scripts.hooks.basic_checks.subprocess.run")
    def test_failure(self, mock_run):
        """Test failed subprocess run."""
        mock_run.return_value = MagicMock(
            returncode=1,
            stdout="",
            stderr="error output",
        )
        passed, output = _run_subprocess(["false"], timeout=10, description="Test")
        assert passed is False
        assert "error output" in output

    @patch("tools.scripts.hooks.basic_checks.subprocess.run")
    def test_timeout(self, mock_run):
        """Test subprocess timeout."""
        mock_run.side_effect = subprocess.TimeoutExpired("cmd", 10)
        passed, output = _run_subprocess(["sleep", "100"], timeout=1, description="Test")
        assert passed is False
        assert "timed out" in output

    @patch("tools.scripts.hooks.basic_checks.subprocess.run")
    def test_command_not_found(self, mock_run):
        """Test command not found."""
        mock_run.side_effect = FileNotFoundError()
        passed, output = _run_subprocess(["nonexistent"], timeout=10, description="Test")
        assert passed is False
        assert "command not found" in output

    @patch("tools.scripts.hooks.basic_checks.subprocess.run")
    def test_combined_stdout_stderr(self, mock_run):
        """Test combined stdout and stderr."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="stdout content",
            stderr="stderr content",
        )
        passed, output = _run_subprocess(["cmd"], timeout=10, description="Test")
        assert passed is True
        assert "stdout content" in output
        assert "stderr content" in output


class TestRunLint:
    """Tests for run_lint function."""

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    def test_run_lint(self, mock_run):
        """Test run_lint calls correct command."""
        mock_run.return_value = (True, "lint output")
        passed, output = run_lint()
        assert passed is True
        assert output == "lint output"
        mock_run.assert_called_once_with(
            __import__("sys").executable and [__import__("sys").executable, "-m", "ruff", "check", "."],
            timeout=120,
            description="Lint",
        )


class TestRunFormatCheck:
    """Tests for run_format_check function."""

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    def test_run_format_check(self, mock_run):
        """Test run_format_check calls correct command."""
        mock_run.return_value = (True, "format output")
        passed, output = run_format_check()
        assert passed is True
        assert output == "format output"
        mock_run.assert_called_once_with(
            [__import__("sys").executable, "-m", "ruff", "format", "--check", "."],
            timeout=120,
            description="Format",
        )


class TestRunTypecheck:
    """Tests for run_typecheck function."""

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.sys.executable", "python")
    def test_run_typecheck(self, mock_run):
        """Test run_typecheck calls correct command (与 CI/pyproject 口径对齐)."""
        mock_run.return_value = (True, "typecheck output")
        passed, output = run_typecheck()
        assert passed is True
        assert output == "typecheck output"
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        kwargs = mock_run.call_args[1]
        assert args[0] == "python"
        assert "-m" in args
        assert "mypy" in args
        # 统一口径：tools 全包 + .jcode + ai-dev-framework/src
        assert "tools" in args
        assert ".jcode" in args
        assert "ai-dev-framework/src" in args
        assert "tools/scripts/" not in args
        assert kwargs["timeout"] == 180


class TestRunTests:
    """Tests for run_tests function."""

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.sys.executable", "python")
    def test_run_tests(self, mock_run, monkeypatch: pytest.MonkeyPatch):
        """Test run_tests calls correct command.

        本用例断言快层口径（输出以「覆盖率未测（快层）」开头），须与进程
        环境隔离：ADG_TEST_FULL=1（make test-full 口径）会让 run_tests
        走全量分支而使断言恒假，故先删除该 env 再调用。
        """
        monkeypatch.delenv("ADG_TEST_FULL", raising=False)
        monkeypatch.delenv("ADG_TEST_RERUNS", raising=False)
        mock_run.return_value = (True, "test output")
        passed, output = run_tests()
        assert passed is True
        assert output.endswith("test output")
        assert output.startswith("覆盖率未测（快层）")
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        assert args[0] == "python"
        assert "-m" in args
        assert "pytest" in args
        assert "tests/" in args
        assert "--cov=tools" in args, "本地门禁口径应与 CI 一致(--cov=tools), 见 basic_checks.run_tests"
        # hook 入口脚本目录必须与 tools/ 一同纳入覆盖率门禁。
        # 该目录曾完全在门禁之外，劣化不会触发任何报警。
        assert "--cov=.jcode/scripts" in args
        assert "--tb=short" in args


# run_security 末尾内置 secret 扫描经门面 scan_secrets 注入干净结果: 保留 _run_builtin_secret_scan 真实分支, 不再真实全仓扫描, 故去 slow 留快层。
def _clean_scan_result() -> _SecretScanResult:
    return _SecretScanResult(findings=[], scanned_files=3, scan_duration_ms=1, tools_used=["builtin-regex"], errors=[])


class TestRunSecurity:
    """Tests for run_security function."""

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.scan_secrets")
    def test_run_security_pass(self, mock_scan, mock_run):
        """Test run_security when both checks pass."""
        mock_scan.return_value = _clean_scan_result()
        mock_run.side_effect = [
            (True, "bandit output"),  # bandit
            (True, "audit output"),  # pip-audit
        ]
        passed, output = run_security()
        assert passed is True
        assert "bandit output" in output
        assert "audit output" in output
        assert "No secrets found" in output
        assert mock_run.call_count == 2
        mock_scan.assert_called_once()

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.scan_secrets")
    def test_run_security_bandit_fail(self, mock_scan, mock_run):
        """Test run_security when bandit fails."""
        mock_scan.return_value = _clean_scan_result()
        mock_run.side_effect = [
            (False, "bandit failed"),
            (True, "audit output"),
        ]
        passed, output = run_security()
        assert passed is False
        assert "bandit failed" in output

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.scan_secrets")
    def test_run_security_audit_fail(self, mock_scan, mock_run):
        """Test run_security when pip-audit fails."""
        mock_scan.return_value = _clean_scan_result()
        mock_run.side_effect = [
            (True, "bandit output"),
            (False, "audit failed"),
        ]
        passed, output = run_security()
        assert passed is False
        assert "audit failed" in output
        assert "检出已知漏洞" in output

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.scan_secrets")
    def test_run_security_bandit_missing_degrades(self, mock_scan, mock_run):
        """bandit 未安装时降级跳过, 内置 secret 扫描仍强制运行, 门禁不因此失败.

        复现 Constraints Gate 失败: 约束门禁作业只装 dev extras, 若 bandit
        未装进当前 venv, _run_subprocess 返回 (False, "... command not found"),
        此前 run_security 直接把它记失败, 与 pip-audit 已有的未安装降级不一致。
        """
        mock_scan.return_value = _clean_scan_result()
        mock_run.side_effect = [
            (False, "Bandit: command not found: bandit"),
            (True, "audit output"),
        ]
        passed, output = run_security()
        assert passed is True
        assert "bandit 状态: 未安装" in output
        assert "secret-scan" in output
        assert "No secrets found" in output
        mock_scan.assert_called_once()

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.scan_secrets")
    def test_run_security_bandit_missing_still_fails_on_secret(self, mock_scan, mock_run):
        """bandit 缺失降级不放行内置扫描命中的 secret: 内置扫描失败仍使门禁失败."""
        mock_scan.return_value = _SecretScanResult(
            findings=[_SecretFinding(tool="builtin-regex", rule_id="aws-key", file="x.py", line=1, severity="high")],
            scanned_files=1,
            scan_duration_ms=1,
            tools_used=["builtin-regex"],
            errors=[],
        )
        mock_run.side_effect = [
            (False, "Bandit: command not found: bandit"),
            (True, "audit output"),
        ]
        passed, output = run_security()
        assert passed is False
        assert "secret(s)" in output

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    @patch("tools.scripts.hooks.basic_checks.scan_secrets")
    def test_run_security_audit_missing_degrades(self, mock_scan, mock_run):
        """pip-audit 未安装时按 || true 降级跳过，security 门禁不因此失败。"""
        mock_scan.return_value = _clean_scan_result()
        mock_run.side_effect = [
            (True, "bandit output"),
            (False, "pip-audit: command not found: pip-audit"),
        ]
        passed, output = run_security()
        assert passed is True
        assert "降级跳过" in output
        assert mock_run.call_count == 2


class TestRunLintFiles:
    """Tests for run_lint_files function."""

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    def test_run_lint_files_with_paths(self, mock_run):
        """Test run_lint_files with file paths."""
        mock_run.return_value = (True, "lint output")
        paths = ["src/file1.py", "src/file2.py"]
        passed, output = run_lint_files(paths)
        assert passed is True
        mock_run.assert_called_once_with(
            [__import__("sys").executable, "-m", "ruff", "check", "src/file1.py", "src/file2.py"],
            timeout=60,
            description="Lint",
        )

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    def test_run_lint_files_empty(self, mock_run):
        """Test run_lint_files with empty list."""
        passed, output = run_lint_files([])
        assert passed is True
        assert "No Python files to lint" in output
        mock_run.assert_not_called()


class TestRunFormatFiles:
    """Tests for run_format_files function."""

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    def test_run_format_files_with_paths(self, mock_run):
        """Test run_format_files with file paths."""
        mock_run.return_value = (True, "format output")
        paths = ["src/file1.py", "src/file2.py"]
        passed, output = run_format_files(paths)
        assert passed is True
        mock_run.assert_called_once_with(
            [__import__("sys").executable, "-m", "ruff", "format", "--check", "src/file1.py", "src/file2.py"],
            timeout=60,
            description="Format",
        )

    @patch("tools.scripts.hooks.basic_checks._run_subprocess")
    def test_run_format_files_empty(self, mock_run):
        """Test run_format_files with empty list."""
        passed, output = run_format_files([])
        assert passed is True
        assert "No Python files to format-check" in output
        mock_run.assert_not_called()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
