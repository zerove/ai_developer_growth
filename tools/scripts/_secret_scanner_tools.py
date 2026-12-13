"""秘钥扫描工具运行器混入（ADR-103 模式拆分，只供门面 SecretScanner 组合使用）。

仅组合类（门面 secret_scanner.SecretScanner）完整；直接导入本混入将缺
__init__/scan/_build_scan_types。SecretFinding 构造点经门面解析器
（_secret_scanner_resolver._resolve_attr）读取门面当前属性，注解用显式导入。
"""

from __future__ import annotations

import json
import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from tools.scripts._secret_scanner_finding import SecretFinding
from tools.scripts._secret_scanner_resolver import _resolve_attr

logger = logging.getLogger("tools.scripts.secret_scanner")


class _SecretScannerToolsMixin:
    """三工具运行器（见模块 docstring：消费须从门面导入组合类）。"""

    allowlist: list[str]
    entropy_threshold: float
    verify_active: bool

    def _run_gitleaks(self, path: Path, scan_type: str) -> list[SecretFinding]:
        """运行 gitleaks

        V2.21 P5-3 拆分: 抽 _build_gitleaks_cmd 收口 cmd 构造 (3 scan_type 守卫 + allowlist),
        _parse_gitleaks_output 收口 stdout 解析 + 9 字段 SecretFinding 构造,
        主函数仅 try/except + 委托.
        """
        cmd = self._build_gitleaks_cmd(path, scan_type)
        findings: list[SecretFinding] = []
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.stdout:
                findings = self._parse_gitleaks_output(result.stdout)
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            logger.warning(f"gitleaks failed: {e}")
        return findings

    def _build_gitleaks_cmd(self, path: Path, scan_type: str) -> list[str]:
        """构造 gitleaks 命令行 (实例级 helper).

        Args:
            path: 扫描路径
            scan_type: workspace/git-history/pr-diff

        Returns:
            完整 cmd 列表
        """
        cmd = ["gitleaks", "detect", "--source", str(path), "--report-format", "json", "--verbose"]

        if scan_type == "workspace":
            cmd.extend(["--no-git"])
        elif scan_type == "pr-diff":
            cmd.extend(["--staged"])
        # git-history: 默认扫描历史, 无额外参数

        if self.allowlist:
            allowlist_path = self._write_allowlist_file()
            if allowlist_path is not None:
                cmd.extend(["--config", allowlist_path])

        return cmd

    def _write_allowlist_file(self) -> str | None:
        """写入 gitleaks allowlist 临时文件 (实例级 helper).

        Returns:
            临时文件路径 (None if 写入失败)
        """
        try:
            with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
                f.write("[allowlist]\n")
                for pattern in self.allowlist:
                    f.write(f'  paths = ["{pattern}"]\n')
                return f.name
        except OSError as e:
            logger.warning(f"Failed to write allowlist file: {e}")
            return None

    def _parse_gitleaks_output(self, stdout: str) -> list[SecretFinding]:
        """解析 gitleaks JSON 输出 (实例级 helper).

        Args:
            stdout: gitleaks 原始输出

        Returns:
            SecretFinding 列表
        """
        findings: list[SecretFinding] = []
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            logger.warning("gitleaks output not valid JSON")
            return findings

        for item in data:
            findings.append(self._build_gitleaks_finding(item))
        return findings

    def _build_gitleaks_finding(self, item: dict[str, Any]) -> SecretFinding:
        """从 gitleaks item 构造 SecretFinding (实例级 helper).

        Args:
            item: gitleaks JSON item

        Returns:
            SecretFinding 对象
        """
        entropy = item.get("Entropy", 0)
        return _resolve_attr("SecretFinding")(
            tool="gitleaks",
            rule_id=item.get("RuleID", "unknown"),
            file=item.get("File", ""),
            line=item.get("StartLine", 0),
            column=item.get("StartColumn"),
            secret=item.get("Secret", "")[:100],  # 截断
            entropy=entropy,
            commit=item.get("Commit"),
            severity="high" if entropy > self.entropy_threshold else "medium",
        )

    def _run_trufflehog(self, path: Path, scan_type: str) -> list[SecretFinding]:
        """运行 trufflehog (V2.21 P5-9 拆分: 抽 _build_trufflehog_cmd + _parse_trufflehog_finding)."""
        findings: list[SecretFinding] = []
        cmd = self._build_trufflehog_cmd(path, scan_type)
        if not cmd:
            return findings
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    findings.append(self._parse_trufflehog_finding(item))
                except json.JSONDecodeError:
                    pass
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            logger.warning(f"trufflehog failed: {e}")

        return findings

    def _build_trufflehog_cmd(self, path: Path, scan_type: str) -> list[str] | None:
        """构造 trufflehog 命令 (模块级 helper, 4 档 scan_type → cmd).

        Args:
            path: 扫描根路径
            scan_type: workspace/git-history/pr-diff

        Returns:
            cmd 列表, 未知 scan_type 返回 None
        """
        cmd_map: dict[str, list[str]] = {
            "workspace": ["trufflehog", "filesystem", "--directory", str(path), "--json", "--no-verification"],
            "git-history": ["trufflehog", "git", "--repo", str(path), "--json", "--no-verification"],
            "pr-diff": [
                "trufflehog",
                "git",
                "--repo",
                str(path),
                "--json",
                "--no-verification",
                "--since-commit",
                "HEAD~1",
            ],
        }
        cmd = cmd_map.get(scan_type)
        if cmd is None:
            return None
        if not self.verify_active:
            cmd.append("--no-verification")
        return cmd

    def _parse_trufflehog_finding(self, item: dict[str, Any]) -> SecretFinding:
        """解析单条 trufflehog JSON finding (trufflehog 输出结构 嵌套较深).

        Args:
            item: trufflehog JSON 字典

        Returns:
            SecretFinding 实例
        """
        sm = item.get("SourceMetadata", {}).get("Data", {})
        fs = sm.get("Filesystem", {})
        git = sm.get("Git", {})
        return _resolve_attr("SecretFinding")(
            tool="trufflehog",
            rule_id=item.get("DetectorType", "unknown"),
            file=fs.get("file", ""),
            line=fs.get("line", 0),
            secret=item.get("Raw", "")[:100],
            entropy=None,
            commit=git.get("commit", ""),
            severity="high",
        )

    def _run_detect_secrets(self, path: Path, scan_type: str) -> list[SecretFinding]:
        """运行 detect-secrets (基线模式)"""
        findings: list[SecretFinding] = []

        if scan_type != "workspace":
            return findings  # detect-secrets 主要用于工作区

        # 生成/更新基线
        baseline_path = path / ".secrets.baseline"
        cmd = ["detect-secrets", "scan", "--baseline", str(baseline_path)]

        try:
            subprocess.run(cmd, cwd=path, capture_output=True, text=True, timeout=120)
            if baseline_path.exists():
                with open(baseline_path) as f:
                    baseline = json.load(f)
                for file_path, secrets in baseline.get("results", {}).items():
                    for secret in secrets:
                        findings.append(
                            _resolve_attr("SecretFinding")(
                                tool="detect-secrets",
                                rule_id=secret.get("type", "unknown"),
                                file=file_path,
                                line=secret.get("line_number", 0),
                                column=None,
                                secret=secret.get("hashed_secret", "")[:20],
                                entropy=None,
                                commit=None,
                                severity="medium",
                            )
                        )
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            logger.warning(f"detect-secrets failed: {e}")

        return findings


__all__ = ["_SecretScannerToolsMixin"]
