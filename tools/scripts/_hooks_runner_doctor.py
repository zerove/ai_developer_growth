"""hooks_runner doctor 自检域（拆分自 hooks_runner，P2#2）。

工具探测与同域兄弟调用一律经门面解析：测试以 ``patch.object``
替换门面 ``subprocess.run`` / ``_doctor_check_*`` 时真实路径读到当前值；
函数体由 AST 段落逐字搬移，仅调用点改为经门面解析。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

from tools.scripts._hooks_runner_resolver import _facade


def _check_pre_commit_hook() -> tuple[bool, str]:
    """检查 .git/hooks/pre-commit 是否健康（本次会话曾因环境损坏阻断提交）。"""
    hook = Path(".git/hooks/pre-commit")
    if not hook.exists():
        return True, "pre-commit 钩子未安装（跳过）"
    text = hook.read_text(encoding="utf-8", errors="replace")
    # pre-commit 生成脚本头部声明 INSTALL_PYTHON
    install_python: Path | None = None
    for line in text.splitlines():
        if line.startswith("INSTALL_PYTHON="):
            install_python = Path(line.split("=", 1)[1].strip())
            break
    if install_python is None:
        return True, "非 pre-commit 生成的钩子（跳过环境校验）"
    if not install_python.is_file():
        return False, (
            f"pre-commit 钩子指向不存在的 Python: {install_python}；"
            f"修复: mise install python 或 pre-commit uninstall && pre-commit install"
        )
    try:
        probe = _facade().subprocess.run(
            [str(install_python), "-m", "pre_commit", "--version"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (_facade().subprocess.TimeoutExpired, OSError) as e:
        return False, f"pre-commit 探测失败: {e}"
    if probe.returncode != 0:
        return False, f"{install_python} 缺少 pre_commit 模块；修复: {install_python} -m pip install pre-commit"
    return True, f"pre-commit 健康 ({install_python})"


def _check_tool_available(cmd: list[str], name: str, required: bool, hint: str = "") -> tuple[bool, str, bool]:
    """探测外部工具可用性。返回 (通过, 描述, 是否必需)。"""
    try:
        result = _facade().subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )
        ok = result.returncode == 0
    except (_facade().subprocess.TimeoutExpired, OSError):
        ok = False
    desc = f"{'✅' if ok else ('❌' if required else '⚠️ ')} {name}"
    if not ok and hint:
        desc += f" ({hint})"
    return ok or not required, desc, required


def _doctor_check_toolchain(checks: list[tuple[bool, str, bool]]) -> None:
    """检查外部工具链可用性并打印结果（仅必需项缺失才使门禁失败）。

    required 必须与实际门禁用法一致：security 检查中 pip-audit 是 `|| true`
    可选降级，若在此标为必需会导致 doctor 在完全健康的机器上返回非零——
    监控工具误报会使人开始忽略它，比不监控更糟。

    声明为可选是因为离线/未装环境需降级（未安装或网络失败不使 security
    门禁失败，见 _basic_checks_config 的三态实现），但项目开发环境应装：
    pip-audit 已声明在 requirements-dev.txt 与 pyproject 的 dev-core/dev 组，
    本机装好后此项显示已安装；可选只为无网/未装的边缘环境兜底。
    """
    tools_to_check: list[tuple[list[str], str, bool, str]] = [
        ([sys.executable, "-m", "ruff", "--version"], "ruff", True, "pip install ruff"),
        ([sys.executable, "-m", "mypy", "--version"], "mypy", True, "pip install mypy"),
        ([sys.executable, "-m", "pytest", "--version"], "pytest", True, "pip install pytest"),
        (["bandit", "--version"], "bandit", True, "pip install bandit"),
        (
            # 用 sys.executable -m pip_audit 而非裸 pip-audit：裸命令名依赖 PATH
            # 是否含 .venv/bin，未激活 venv 时会误判未安装（与 ruff/mypy/pytest 同口径）。
            [sys.executable, "-m", "pip_audit", "--version"],
            "pip-audit",
            False,
            "pip install pip-audit (可选：离线/未装环境需降级，但项目开发环境应装；已声明于 requirements-dev.txt 与 pyproject dev 组)",
        ),
    ]
    for cmd, name, required, hint in tools_to_check:
        ok, desc, req = _facade()._check_tool_available(cmd, name, required, hint)
        checks.append((ok, desc, req))
        print(desc)


def _doctor_check_plugins() -> None:
    """检查 pytest 加速插件（可选，缺失自动降级）。"""
    for module, label in [
        ("xdist", "pytest-xdist (并行测试)"),
        ("pytest_rerunfailures", "pytest-rerunfailures (flaky 重试)"),
        ("pytest_cov", "pytest-cov (覆盖率门禁)"),
    ]:
        try:
            # 用 find_spec 判存在性: 比 __import__ 更轻（不执行模块顶层代码）,
            # 也不会被项目自定义安全规则 sec-001 (动态执行入口) 命中。
            if importlib.util.find_spec(module) is None:
                raise ImportError(module)
            print(f"✅ {label}")
        except (ImportError, ValueError):
            print(f"⚠️  {label} 未安装，将自动降级")


def _doctor_check_hooks_json(root: Path, checks: list[tuple[bool, str, bool]]) -> None:
    """检查 hooks.json 可解析性。"""
    hooks_json = root / ".jcode" / "hooks.json"
    try:
        json.loads(hooks_json.read_text(encoding="utf-8"))
        hooks_ok = True
        hooks_desc = "✅ hooks.json 可解析"
    except Exception as e:  # noqa: BLE001 - 自检需要捕获全部异常并报告
        hooks_ok = False
        hooks_desc = f"❌ hooks.json 解析失败: {e}"
    checks.append((hooks_ok, "hooks.json", True))
    print(hooks_desc)


def _handle_doctor(args: argparse.Namespace) -> int:
    """门禁健康自检: 校验钩子环境、工具链、pytest 插件与基线完整性。

    必需项缺失返回 1（CI 应失败），可选项缺失仅警告。
    """
    root = args.path
    checks: list[tuple[bool, str, bool]] = []

    print("=" * 60)
    print("  HOOKS DOCTOR - 门禁环境自检")
    print("=" * 60)

    # 1. git 仓库
    git_ok = (root / ".git").exists()
    checks.append((git_ok, "git 仓库" if git_ok else "❌ 不是 git 仓库", True))
    print(f"{'✅' if git_ok else '❌'} git 仓库: {root}")

    # 2. pre-commit 钩子健康
    pc_ok, pc_desc = _facade()._check_pre_commit_hook()
    checks.append((pc_ok, "pre-commit 钩子", False))
    print(f"{'✅' if pc_ok else '❌'} {pc_desc}")

    # 3-4. 工具链与插件
    _facade()._doctor_check_toolchain(checks)
    _facade()._doctor_check_plugins()

    # 5. 基线文件结构校验
    from tools.scripts.hooks.domain_checks import validate_baseline_structure

    baseline_file = root / ".jcode" / "baseline.json"
    bl_ok, bl_desc = validate_baseline_structure(baseline_file)
    checks.append((bl_ok, "质量基线文件", True))
    print(f"{'✅' if bl_ok else '❌'} 质量基线: {bl_desc}")

    # 6. hooks.json 可解析
    _facade()._doctor_check_hooks_json(root, checks)

    failed_required = [d for ok, d, req in checks if not ok and req]
    print("=" * 60)
    if failed_required:
        print(f"❌ DOCTOR: {len(failed_required)} 项必需检查未通过")
        for d in failed_required:
            print(f"   - {d}")
        print("=" * 60)
        return 1
    print("✅ DOCTOR: 全部必需检查通过")
    print("=" * 60)
    return 0


def _handle_ci_heartbeat(args: argparse.Namespace) -> int:
    """探测远端 CI 是否真的执行过 job（ADR-057）。

    与 doctor 的区别：doctor 检查本地工具链，ci-heartbeat 检查门禁本身
    是否还活着。必须运行在 CI 之外——配额耗尽时 CI 内的检测器会一并死亡。
    """
    argv = ["--workflow", args.workflow, "--stale-hours", str(args.stale_hours)]
    if args.repo:
        argv += ["--repo", args.repo]
    if args.json:
        argv.append("--json")
    if args.alert:
        argv.append("--alert")
    from tools.scripts.ci_heartbeat import main as heartbeat_main

    return heartbeat_main(argv)
