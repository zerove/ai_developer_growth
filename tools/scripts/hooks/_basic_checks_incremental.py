"""basic_checks 增量测试域（ADR-130 拆分真源）。函数体逐字迁移。

内部互调（_changed_files/_tests_for_modules/_plugin_available/_setting/
_get_test_reruns/_get_timeout/_run_subprocess/run_tests）全部经门面解析保 patch 面；
_scan_secrets 经门面解析。
"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

from tools.scripts._common import _run_git_name_only as _run_git_name_only  # noqa: PLC0414 供解析器回退
from tools.scripts.hooks._basic_checks_resolver import _resolve_attr


def _plugin_available(module: str) -> bool:
    """检测 pytest 插件是否可导入（不可用时优雅降级为串行/无重试）。"""
    try:
        # find_spec 只查存在性, 不执行模块顶层代码 (也不触发 sec-001 规则)。
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _changed_files(base: str) -> tuple[list[Path], bool]:
    """获取相对 base ref 变更的所有文件（ADR-093 委托 _common 真源内核）。

    Returns:
        (文件列表, 是否成功获取)。成功时 ok=True（空列表表示无变更）；失败时 ok=False。
    """
    return _resolve_attr("_run_git_name_only")(
        ["git", "diff", "--name-only", "--diff-filter=ACMR", base],
        cwd=None,
        timeout=30,
    )


def _changed_python_files(base: str) -> tuple[list[Path], bool]:
    """获取相对 base ref 变更的 Python 文件。

    Returns:
        (Python 文件列表, 是否成功获取)
    """
    files, ok = _resolve_attr("_changed_files")(base)
    if not ok:
        return [], False
    return [p for p in files if p.suffix == ".py"], True


def _matches_module(test_file: Path, stem: str, module_path: str) -> bool:
    """测试文件是否覆盖某模块 (同名约定或 import 反查, Phase 36c cc 拆分).

    Returns:
        True 表示该测试文件与变更模块相关
    """
    if test_file.name in (f"test_{stem}.py", f"test_{stem}_checks.py"):
        return True
    try:
        head = test_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return module_path in head or f"from {module_path}" in head or f"import {stem}" in head


def _tests_for_modules(changed: list[Path], tests_dir: Path = Path("tests")) -> list[Path]:
    """启发式映射: 变更模块 → 可能覆盖它的测试文件。

    规则:
    1. 变更文件本身在 tests/ 下 → 直接收入
    2. 同名约定: tools/scripts/foo.py → tests/test_foo.py / tests/foo/test_*.py
    3. import 反查: 测试文件文本中出现该模块路径或模块名

    仅处理主仓库 tests/ 子树内的变更；`examples/` 下属于独立示例项目，
    其测试由对应示例的 CI（jobs-example-tests）自行执行，本仓库增量门禁不
    做范围映射（含其 tests/ 夹名，避免误把示例测试打进根 venv）。
    """
    selected: set[Path] = set()
    all_tests = list(tests_dir.rglob("test_*.py"))
    for changed_file in changed:
        if "examples" in changed_file.parts:
            continue
        parts = changed_file.parts
        if "tests" in parts:
            selected.add(changed_file)
            continue
        stem = changed_file.stem
        module_path = str(changed_file.with_suffix("")).replace("/", ".").lstrip("./")
        for test_file in all_tests:
            if _resolve_attr("_matches_module")(test_file, stem, module_path):
                selected.add(test_file)
    return sorted(selected)


def _uncovered_changed_modules(changed: list[Path], targets: list[Path]) -> bool:
    """变更模块在增量范围内找不到匹配测试时回退全量 —— 不漏检。

    启发式映射（`_tests_for_modules`）靠"同名约定/import 反查"枚举测试；
    行为测试（只经 `docs/`、功能门禁等触碰、不 import 模块）会被漏掉 ——
    比如 `link_auditor.py` 的 `docs/archive/README.md` 孤儿判定测试
    `test_doc_index_reachability` 此前被本地增量放行、远端 CI 才抓到。
    """
    for changed_file in changed:
        if "examples" in changed_file.parts or "tests" in changed_file.parts:
            continue
        stem = changed_file.stem
        module_path = str(changed_file.with_suffix("")).replace("/", ".").lstrip("./")
        if not any(_resolve_attr("_matches_module")(t, stem, module_path) for t in targets):
            return True
    return False


# ── 行为测试注册表 ──────────────────────────────────────────────
# 跨文件行为测试: 改动模块 X 后除启发式枚举外也跑这些测试。
# 历史上远端 CI full-suite 才抓到的漏洞均在此登记:
#   - link_auditor.py 改 archive 层跳过时, test_doc_index_reachability
#     （MOC 孤儿判定）被本地增量放行, 远端 CI 才抓到 —— 先前借同名约定
#     测试 test_link_auditor.py 覆盖, 但它不经 import 触及 MOC 逻辑。
BEHAVIOR_TESTS: dict[str, list[str]] = {
    "link_auditor": ["test_doc_index_reachability.py"],
}


def _add_behavior_tests(changed: list[Path], targets: list[Path]) -> list[Path]:
    """合并注册表中为变更模块声明的行为测试（按文件名匹配，不存在则忽略）。"""
    extra: set[Path] = set()
    for changed_file in changed:
        for name in _resolve_attr("BEHAVIOR_TESTS").get(changed_file.stem, []):
            candidate = Path("tests") / name
            if candidate.is_file():
                extra.add(candidate)
    return sorted(set(targets) | extra)


def _incremental_cmd(targets: list[Path]) -> list[str]:
    """组装增量 pytest 命令（工人/重跑插件按配置追加）。"""
    cmd = [
        _resolve_attr("sys").executable,
        "-m",
        "pytest",
        *[str(t) for t in targets],
        "-v",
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
    return cmd


def run_tests_incremental(base: str = "HEAD") -> tuple[bool, str]:
    """只运行受变更影响的测试（时间预算分层的 PR 级入口）。

    无法确定受影响范围时回退全量，保证不漏检。
    """
    # 检查 base 是否可解析（fail-closed）
    try:
        _resolve_attr("subprocess").run(
            ["git", "rev-parse", "--verify", base],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
    except (subprocess.SubprocessError, OSError):  # noqa: BLE001 -- git 子进程边界，失败回退全量测试
        return _resolve_attr("run_tests")()

    changed, ok = _resolve_attr("_changed_python_files")(base)
    if not ok:
        return _resolve_attr("run_tests")()
    if not changed:
        return True, "No changed Python files; incremental test skipped"

    targets = _resolve_attr("_tests_for_modules")(changed)
    if not targets or _resolve_attr("_uncovered_changed_modules")(changed, targets):
        # 无法确定受影响范围时回退全量 —— 保证不漏检
        return _resolve_attr("run_tests")()
    targets = _resolve_attr("_add_behavior_tests")(changed, targets)
    cmd = _incremental_cmd(targets)
    timeout = _resolve_attr("_get_timeout")("test_incremental", 300)
    passed, output = _resolve_attr("_run_subprocess")(cmd, timeout=timeout, description="Incremental tests")
    summary = f"Incremental scope: {len(targets)} test file(s) for {len(changed)} changed file(s)\n{output}"
    return passed, summary
