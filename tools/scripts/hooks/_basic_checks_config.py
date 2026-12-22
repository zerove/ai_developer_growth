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


def _get_test_full() -> bool:
    """是否跑全量+覆盖率门禁：环境变量 ADG_TEST_FULL 优先于配置 test_full。

    沿用 _get_test_reruns 同风格：环境变量优先、其次配置、缺失返默认 False。
    取值 1/true/yes/on 视为开启，其余（含 0/false）视为关闭。
    """
    env_val = os.environ.get("ADG_TEST_FULL")
    if env_val is not None:
        return env_val.strip().lower() in ("1", "true", "yes", "on")
    try:
        v = _resolve_attr("_setting")("test_full", False)
        return str(v).strip().lower() in ("1", "true", "yes", "on") if isinstance(v, str) else bool(v)
    except Exception:  # noqa: BLE001 -- 配置值转换兜底，失败返默认值
        return False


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


def _append_test_options(cmd: list[str], full: bool) -> None:
    """按快层/全量与配置拼装并行、重试与覆盖率选项（就地追加 cmd）。"""
    workers = _resolve_attr("_setting")("test_workers", "auto")
    if workers and str(workers) not in ("0", "None") and _resolve_attr("_plugin_available")("xdist"):
        cmd += ["-n", str(workers)]
    reruns = _resolve_attr("_get_test_reruns")(2)
    if reruns > 0 and _resolve_attr("_plugin_available")("pytest_rerunfailures"):
        cmd += ["--reruns", str(reruns), "--reruns-delay", "1"]
    cov_min = int(str(_resolve_attr("_setting")("cov_min", 60)))
    if full and cov_min > 0:
        cmd += ["--cov-fail-under", str(cov_min)]


def _get_testpaths() -> list[str]:
    """测试路径真源：仓库根 pytest.ini 的 [pytest] testpaths。

    读取失败或为空时回退硬编码默认（与 pytest.ini 当前内容一致），保证
    门禁不因配置解析故障静默跑空。行为变化（ADR-143）：此前 run_tests
    只跑仓库 tests/；对齐后框架测试 ai-dev-framework/tests 一并纳入
    官方快层/全量路径，与裸跑 pytest（走 testpaths）同源。
    """
    import configparser

    try:
        parser = configparser.ConfigParser()
        ini_path = Path(__file__).resolve().parents[3] / "pytest.ini"
        parser.read(ini_path, encoding="utf-8")
        raw = parser.get("pytest", "testpaths", fallback="")
        paths = [p.strip() for p in raw.replace("\n", " ").replace(",", " ").split() if p.strip()]
        if paths:
            # 保留尾部斜杠形态（与历史 "tests/" 一致），路径等价语义不变。
            return [f"{p.rstrip('/')}/" for p in paths]
    except Exception:  # noqa: BLE001 -- 配置读取边界，失败回退硬编码默认
        logger.debug("读取 pytest.ini testpaths 失败，回退硬编码默认", exc_info=True)
    # 回退默认：与 pytest.ini [pytest] testpaths 当前内容保持一致（真源仍是 pytest.ini）。
    return ["tests/", "ai-dev-framework/tests/"]


def run_tests() -> tuple[bool, str]:
    """Run pytest test suite with coverage gate, parallel workers and flaky retry.

    配置项（[tool.adg]）:
    - test_workers: xdist 并行数，"auto" 或整数；0/None 禁用
    - test_reruns: flaky 重试次数；0 禁用
    - cov_min: 覆盖率门禁百分比；0 禁用（仅全量模式生效）
    - test_full: 是否跑全量+覆盖率；环境变量 ADG_TEST_FULL 优先（沿用 ADG_TEST_RERUNS 同风格）
    默认快层：-m "not slow" 且不带 --cov-fail-under，输出标注覆盖率未测；
    全量模式与旧行为等价（无 -m 过滤、带 --cov-fail-under）。
    测试路径真源为仓库根 pytest.ini 的 [pytest] testpaths（见 _get_testpaths），
    与裸跑 pytest 同源；行为变化（ADR-143）：框架测试 ai-dev-framework/tests
    纳入官方路径，此前 run_tests 只跑仓库 tests/。
    差异记录（ADR-143）：快层仍拼 --cov 参数但不拼 --cov-fail-under
    （_append_test_options 负责），与 Makefile 历史快层口径保持一致。
    插件缺失时自动降级，不会导致门禁误报。
    """
    cmd = [
        _resolve_attr("sys").executable,
        "-m",
        "pytest",
        *_resolve_attr("_get_testpaths")(),
        "-v",
        # 与 CI (jobs/tests.yml) 同一口径: --cov=tools。此前本地用 --cov=tools/scripts
        # 把 tools/ 下 9 个子包(约 2540 LOC)排除在度量外致覆盖率偏高;纳入后实测
        # 总覆盖率 87.15%,仍高于 80% 门禁。
        "--cov=tools",  # 与 CI 同口径(纳入 tools/ 全子包,见 jobs-tests.yml)
        "--cov=.jcode/scripts",
        "--cov-report=term-missing",
        "--tb=short",
        "-p",
        "no:cacheprovider",
    ]

    full = _resolve_attr("_get_test_full")()
    if not full:
        cmd += ["-m", "not slow"]
    _append_test_options(cmd, full)

    # 超时用于**兜住挂死**, 不是性能指标。此前固定 900s, 但健康状态下实测全量
    # 需要 902s(空闲) ~ 1277s(有负载), 于是该守卫会随机报失败 —— 一个在代码
    # 正常时误报的守卫比没有守卫更糟, 它会训练人用 --no-verify 绕过。
    # 取 1800s: 约为观测上限的 1.4 倍, 既留出余量又仍能兜住真正的挂死。
    timeout = _resolve_attr("_get_timeout")("test", 1800)
    passed, output = _resolve_attr("_run_subprocess")(cmd, timeout=timeout, description="Tests")
    if not full:
        output = "覆盖率未测（快层）：默认跳过 slow 用例且未启用覆盖率门禁\n" + output
    return passed, output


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


# pip-audit 网络失败类输出片段（实测依据：pip-audit 2.10.1 离线时输出
# "ERROR:pip_audit._cli:Could not connect to OSV's vulnerability feed" +
# "Tip: your network may be blocking this service"，退出码同为 1；
# 漏洞检出时输出 "Found N known vulnerabilities"，故必须靠文本分流）。
_PIP_AUDIT_NETWORK_MARKERS = (
    "Could not connect",
    "network may be blocking",
    "ConnectTimeout",
    "ConnectionError",
    "Max retries exceeded",
    "Name or service not known",
    "Temporary failure in name resolution",
    "timed out after",
    "ServiceError",
)


def _is_pip_audit_network_failure(output: str) -> bool:
    """判断 pip-audit 输出是否为网络/离线失败（区别于检出漏洞）。"""
    if "known vulnerabilities" in output:
        return False
    return any(marker in output for marker in _PIP_AUDIT_NETWORK_MARKERS)


def _classify_bandit(passed: bool, out: str) -> tuple[bool, str]:
    """bandit 二态分类: 未安装降级跳过, 真实扫描失败保持失败.

    ``_run_subprocess`` 对 FileNotFoundError 的统一输出为
    ``"{description}: command not found: {cmd[0]}"``（见 _basic_checks_runner),
    与 pip-audit 的未安装降级同口径。不走 ``python -m bandit`` 而是裸命令,
    是因为 bandit 的 console script 入口在 PATH 缺失时即走此路; 同时
    dev-core 已声明 bandit 依赖（见 pyproject.toml), CI 应装齐, 这里仅兜
    未装齐环境的假失败, 不放行已检出的安全问题。
    """
    if passed:
        return True, out + "\n(bandit 状态: 已运行，未检出中高风险问题)"
    if "command not found" in out:
        return True, out + "\n(bandit 状态: 未安装，按 || true 降级跳过；内置 secret 扫描仍强制运行)"
    return False, out + "\n(bandit 状态: 检出中高风险问题或扫描失败)"


def _classify_pip_audit(passed: bool, out: str) -> tuple[bool, str]:
    """pip-audit 三态分类: 未安装/离线降级跳过, 漏洞检出保持失败.

    实测依据: pip-audit 2.10.1 只有退出码 0/1, 漏洞与网络失败同为 1,
    只能靠输出文本区分 (见 _PIP_AUDIT_NETWORK_MARKERS 注释).
    """
    if passed:
        return True, out + "\n(pip-audit 状态: 已运行，未检出已知漏洞)"
    if "command not found" in out:
        return True, out + "\n(pip-audit 状态: 未安装，按 || true 降级跳过)"
    if _is_pip_audit_network_failure(out):
        return True, out + "\n(pip-audit 状态: 疑似离线/网络失败，按降级跳过；非漏洞检出)"
    return False, out + "\n(pip-audit 状态: 检出已知漏洞或扫描失败)"


def run_security() -> tuple[bool, str]:
    """Run security scan (bandit + pip-audit + builtin secret scan).

    secret 扫描复用 tools.scripts.secret_scanner 的多工具实现:
    gitleaks/trufflehog 不可用时自动回退到内置正则+熵检测。
    """
    results: list[tuple[str, bool, str]] = []

    # bandit: 未安装降级跳过（见 _classify_bandit), 与 pip-audit 同口径;
    # 已检出中高风险问题仍保持失败, 不放行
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
    bandit_passed, bandit_out = _classify_bandit(bandit_passed, bandit_out)
    results.append(("bandit", bandit_passed, bandit_out))

    # pip-audit: || true 可选降级; 三态分类见 _classify_pip_audit (方案 §1.2)
    audit_passed, audit_out = _resolve_attr("_run_subprocess")(
        ["pip-audit", "--desc", "--timeout", "30"],
        timeout=120,
        description="pip-audit",
    )
    audit_passed, audit_out = _classify_pip_audit(audit_passed, audit_out)
    results.append(("pip-audit", audit_passed, audit_out))

    # 内置 secret 扫描
    secret_passed, secret_out = _resolve_attr("_run_builtin_secret_scan")()
    results.append(("secret-scan", secret_passed, secret_out))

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
