"""basic_checks 配置与全量测试/安全域（ADR-130 拆分真源）。函数体逐字迁移。

_setting/_run_subprocess/scan_secrets 经门面解析保 patch 面。
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from tools.scripts._common import ruff_command as ruff_command  # noqa: PLC0414 供解析器回退
from tools.scripts.hooks._basic_checks_resolver import _resolve_attr

logger = logging.getLogger(__name__)


def _setting(key: str, default: object) -> object:
    """读取 [tool.adg] 配置，失败时返回默认值。"""
    try:
        from tools.scripts.app_config import get_setting

        return get_setting(key, default)
    except Exception:  # noqa: BLE001 -- 配置读取边界，失败返默认值
        return default


def _get_test_reruns(default: int = 2) -> int:
    """获取测试重试次数：环境变量 ADG_TEST_RERUNS 优先于配置。"""
    env_val = os.environ.get("ADG_TEST_RERUNS")
    if env_val is not None:
        try:
            v = int(env_val.strip())
            if v >= 0:
                return v
        except ValueError:
            pass
    try:
        v = int(str(_resolve_attr("_setting")("test_reruns", default)))
        return v if v >= 0 else default
    except Exception:  # noqa: BLE001 -- 配置值转换兜底，失败返默认值
        return default


def _get_timeout(name: str, default: int) -> int:
    """从配置读取超时（[tool.adg] timeouts.{name}），失败时返回默认值。"""
    try:
        timeouts = _resolve_attr("_setting")("timeouts", {})
        if isinstance(timeouts, dict) and name in timeouts:
            try:
                return int(timeouts[name])
            except (ValueError, TypeError):
                return default
    except Exception:
        logger.debug("读取超时配置 %s 失败", name, exc_info=True)
    return default


def run_tests() -> tuple[bool, str]:
    """Run pytest test suite with coverage gate, parallel workers and flaky retry.

    配置项（[tool.adg]）:
    - test_workers: xdist 并行数，"auto" 或整数；0/None 禁用
    - test_reruns: flaky 重试次数；0 禁用
    - cov_min: 覆盖率门禁百分比；0 禁用
    插件缺失时自动降级，不会导致门禁误报。
    """
    cmd = [
        _resolve_attr("sys").executable,
        "-m",
        "pytest",
        "tests/",
        "-v",
        # 与 CI (jobs/tests.yml) 同一口径: --cov=tools。此前本地用
        # --cov=tools/scripts, 把 tools/ 下 9 个子包 (dashboard/report/
        # marketplace/cicd/fix_engine/multiproject/chat_integration/
        # ai_recommender/benchmarks, 约 2540 LOC) 排除在度量之外, 本地看到的
        # 覆盖率因此偏高。实测纳入后总覆盖率 87.15%, 仍高于 80% 门禁。
        "--cov=tools",
        "--cov=.jcode/scripts",
        "--cov-report=term-missing",
        "--tb=short",
        "-p",
        "no:cacheprovider",
    ]

    workers = _resolve_attr("_setting")("test_workers", "auto")
    if workers and str(workers) not in ("0", "None") and _resolve_attr("_plugin_available")("xdist"):
        cmd += ["-n", str(workers)]

    reruns = _resolve_attr("_get_test_reruns")(2)
    if reruns > 0 and _resolve_attr("_plugin_available")("pytest_rerunfailures"):
        cmd += ["--reruns", str(reruns), "--reruns-delay", "1"]

    cov_min = int(str(_resolve_attr("_setting")("cov_min", 60)))
    if cov_min > 0:
        cmd += ["--cov-fail-under", str(cov_min)]

    # 超时用于**兜住挂死**, 不是性能指标。此前固定 900s, 但健康状态下实测全量
    # 需要 902s(空闲) ~ 1277s(有负载), 于是该守卫会随机报失败 —— 一个在代码
    # 正常时误报的守卫比没有守卫更糟, 它会训练人用 --no-verify 绕过。
    # 取 1800s: 约为观测上限的 1.4 倍, 既留出余量又仍能兜住真正的挂死。
    timeout = _resolve_attr("_get_timeout")("test", 1800)
    return _resolve_attr("_run_subprocess")(cmd, timeout=timeout, description="Tests")


def _run_builtin_secret_scan() -> tuple[bool, str]:
    """运行内置 secret 扫描（工作区，不含 git 历史——历史扫描留给夜间任务）。"""
    try:
        secret_result = _resolve_attr("scan_secrets")(Path("."), scan_workspace=True, scan_git_history=False)
    except Exception as e:  # noqa: BLE001 - 扫描器故障不应静默放行
        return False, f"secret scanner error: {e}"
    if secret_result.findings:
        lines = [f"❌ {len(secret_result.findings)} secret(s):"]
        for f in secret_result.findings[:20]:
            lines.append(f"  [{f.severity}] {f.rule_id} in {f.file}:{f.line}")
        return False, "\n".join(lines)
    tools = ", ".join(secret_result.tools_used) or "builtin-regex"
    return True, f"No secrets found (tools: {tools})"


def run_security() -> tuple[bool, str]:
    """Run security scan (bandit + pip-audit + builtin secret scan).

    secret 扫描复用 tools.scripts.secret_scanner 的多工具实现:
    gitleaks/trufflehog 不可用时自动回退到内置正则+熵检测。
    """
    results: list[tuple[str, bool, str]] = []

    # bandit
    bandit_passed, bandit_out = _resolve_attr("_run_subprocess")(
        [
            "bandit",
            "-r",
            "tools/scripts/",
            "-f",
            "json",
            "-o",
            "bandit-report.json",
            "-ll",
        ],
        timeout=120,
        description="Bandit",
    )
    results.append(("bandit", bandit_passed, bandit_out))

    # pip-audit: `|| true` 可选降级（与 doctor 声明及 test_gate_hardening 约定一致；
    # 缺失时跳过而非失败。CI 安装 pip-audit，故不影响远端判别力。）
    audit_passed, audit_out = _resolve_attr("_run_subprocess")(
        ["pip-audit", "--desc", "--timeout", "30"],
        timeout=120,
        description="pip-audit",
    )
    if not audit_passed and "command not found" in audit_out:
        audit_passed = True
        audit_out += "\n(pip-audit 未安装，按 || true 降级跳过)"
    results.append(("pip-audit", audit_passed, audit_out))

    # 内置 secret 扫描
    results.append(("secret-scan", *_resolve_attr("_run_builtin_secret_scan")()))

    all_passed = all(r[1] for r in results)
    output = "\n".join(f"=== {r[0]} ===\n{r[2]}" for r in results)
    return all_passed, output


def run_lint_files(paths: list[str]) -> tuple[bool, str]:
    """Run ruff lint on specific files."""
    if not paths:
        return True, "No Python files to lint"
    return _resolve_attr("_run_subprocess")(
        _resolve_attr("ruff_command")("check", *paths), timeout=60, description="Lint"
    )


def run_format_files(paths: list[str]) -> tuple[bool, str]:
    """Run ruff format check on specific files."""
    if not paths:
        return True, "No Python files to format-check"
    return _resolve_attr("_run_subprocess")(
        _resolve_attr("ruff_command")("format", "--check", *paths), timeout=60, description="Format"
    )
