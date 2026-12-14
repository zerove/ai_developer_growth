"""ADR-079 守卫: 可直接执行的脚本必须能以脚本路径启动。

## 为什么需要这个守卫

ADR-079 修好了 `hooks_runner.py` 的自举, 但 16 个测试仍然红。追下去发现
**根因和 ADR-079 记述的不一样**, 且是两个独立原因:

1. **脚本侧**: `validate_language_rules.py` 等脚本以脚本路径执行时
   `sys.path[0]` 是 `tools/scripts/`, 仓库根不在其中, 包绝对导入全崩。
2. **测试注入侧**: 两个测试文件用 `sitecustomize.py` 注入缺陷实现, 而
   `sitecustomize` 在 **Python 启动阶段**执行, 早于任何用户模块导入 ——
   此时 `sys.path` 里还没有仓库根, 注入里的 `from tools.scripts...`
   会失败。该文件里明明有 `[sitecustomize] 注入失败` 的告警, 但失败被
   `try/except` 吞掉后**测试照常继续**, 于是"缺陷没装上 → 走正常路径 →
   断言不成立", 表现成与产品缺陷无法区分的红。

两者都属"静默失效"类: 没有报错, 只有行为对不上。

## 为什么是这个形式

判据取**可执行的验收路径**而非源码检查: 真的起一个子进程, 以脚本路径
跑 `--help`, 要求退出码为 0。只 grep 源码里的 `sys.path` 会出现两类假象 ——
- 已自举的脚本 (如 `hooks_runner.py`) 源码里有引导但探测方法写错会误报 OK;
- `ai_context_manager.py` 先崩在缺 `openai` 依赖上, `grep 'tools'` 抓不到。

实测踩过这两个坑, 故本守卫只认退出码与 stderr。

## 变异验证

回退任一脚本的引导 → 本守卫立即变红;
把 `sitecustomize` 注入改为不引导 → 对应 9 个测试变红。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "tools" / "scripts"

# 必须能以脚本路径直接执行的脚本。逐个加进来时, 理由写在注释里 ——
# 新增条目不得是"顺手一起改", 必须有调用方证据(门禁配置/测试/文档)。
BOOTSTRAP_REQUIRED = [
    # .pre-commit-config.yaml 的 quality-gate / governance-audit 入口
    "hooks_runner.py",
    # tests/test_write_path_fallback_contracts.py 多处以脚本路径调用
    "validate_language_rules.py",
    # tests/test_detect_language.py 等以脚本路径调用
    "detect_language.py",
    # tests/test_generate_fixes.py 以脚本路径调用
    "generate_fixes.py",
]

# 刻意**不**列入清单的脚本（由下方兜底守卫按判据自动覆盖，无需逐个登记）:
# - BOOTSTRAP_REQUIRED：可直接以脚本路径跑 `--help` 的入口（pre-commit/CI 调用方证据）;
# - 其余含 `tools.*` 包绝对导入的脚本：带 argparse 者跑 `--help`（见
#   test_every_pkg_importing_script_bootstraps）, 无 argparse 者用 import-only
#   兜底（runpy.run_path, run_name != "__main__"）补测 —— 见
#   test_pkg_importing_scripts_without_argparse_bootstrap_on_import。
# - 子目录脚本（tools/scripts/<subdir>/）：同样按含包导入判据覆盖; 相对导入
#   脚本（见 RELATIVE_IMPORT_SCRIPTS）以脚本路径执行无合法语义, 显式豁免。

# 子目录下以相对导入（`from .` / `from ..`）为主、无法以脚本路径独立执行的文件。
# 判据取“实测”而非源码形态：以脚本路径做 import-only 执行必然抛
# `attempted relative import with no known parent package`，
# 与它们是否自举无关；收录于此等于承认该执行契约对它们不适用，
# 其正确入口是包上下文（`python -m tools.scripts...`）。
# 豁免项必须书面列明：若文件改走绝对导入，可从名单移除并自动纳入守卫。
RELATIVE_IMPORT_SCRIPTS = {
    "tools/scripts/adg_cli/commands/cmd/cmd_check.py",
    "tools/scripts/rules_engine/validators/cli.py",
}


def _run_as_script(name: str, scripts_dir: Path = SCRIPTS_DIR) -> subprocess.CompletedProcess[str]:
    """以脚本路径执行 `--help` —— 判据是能启动, 不是 help 文本内容。

    刻意不传 PYTHONPATH: 子进程环境必须与 pre-commit / CI 一致, 那里
    仓库根来自 cwd 而非 PYTHONPATH, 多给会让守卫在门禁之外才变红。
    """
    script_path = Path(name) if Path(name).is_absolute() else scripts_dir / name
    return subprocess.run(  # noqa: S603
        [sys.executable, str(script_path), "--help"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=120,
        check=False,
    )


@pytest.mark.parametrize("script", BOOTSTRAP_REQUIRED)
def test_script_runs_by_path(script: str) -> None:
    """以脚本路径执行不得因包导入崩溃。"""
    proc = _run_as_script(script)

    module_error = "No module named" in proc.stderr
    assert not module_error, (
        f"{script} 以脚本路径执行时导入失败:\n{proc.stderr}\n"
        f"sys.path[0] 是脚本所在目录, 仓库根不在其中 —— 需在包绝对导入前引导。"
    )
    assert proc.returncode == 0, f"{script} --help 退出 {proc.returncode}:\n{proc.stderr}"


def test_every_pkg_importing_script_bootstraps() -> None:
    """兜底: 凡含 `tools.*` 包绝对导入的脚本, 必须能以脚本路径启动。

    **为何不用"所有能跑通的脚本都要登记"那种宽判据**: 实测会命中 60 多个
    自包含脚本(add_navigation.py / validate_case_study.py 等), 它们本就没有
    包导入, 不需要自举, 全登记只会制造噪音并让守卫失去信号。

    精确判据是"含包绝对导入" —— 这正是缺陷的必要条件。以启动是否成功来
    判定而非源码匹配, 因为源码匹配看不出引导是否真的在正确位置生效。

    跳过无 argparse 的脚本: 判据靠 `--help` 快速退出, 而无参数解析的脚本
    收到 `--help` 会执行主逻辑(实测 perf_benchmark.py 历史版本 >100s 超时),
    会把守卫拖死。此时由 import-only 兜底
    (`test_pkg_importing_scripts_without_argparse_bootstrap_on_import`)
    补测 —— 本守卫负责"带 argparse"的 `--help` 路径, 兜底负责"无 argparse"的
    模块顶层自举路径, 缺一不可，不留手动维护口径。

    覆盖范围为 tools/scripts 顶层与全部子目录（相对导入脚本除外）:
    """
    unbootstrapped = []

    for candidate in sorted(SCRIPTS_DIR.rglob("*.py")):
        name = candidate.name
        rel = candidate.relative_to(REPO_ROOT).as_posix()
        if name.startswith("_") or candidate.parent == SCRIPTS_DIR and name in set(BOOTSTRAP_REQUIRED):
            continue
        if rel in RELATIVE_IMPORT_SCRIPTS:
            continue
        try:
            src = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not _has_pkg_import(src):
            continue
        if "argparse" not in src:
            continue
        proc = _run_as_script(str(candidate))
        if proc.returncode != 0 or "No module named" in proc.stderr:
            detail = proc.stderr.strip().splitlines()[-1:]
            unbootstrapped.append(f"{rel}: {detail}")

    assert not unbootstrapped, "以下脚本含 tools.* 包绝对导入却无法以脚本路径启动(ADR-079 要求自举):\n" + "\n".join(
        unbootstrapped
    )


def _has_pkg_import(src: str) -> bool:
    """是否含顶层 `tools.*` 包绝对导入。

    刻意只看行首 —— 缩进的 import 位于函数/条件块内, 不参与启动期解析。
    """
    return any(line.startswith(("from tools.", "from tools ", "import tools.")) for line in src.splitlines())


def test_pkg_importing_scripts_without_argparse_bootstrap_on_import() -> None:
    """兜底(无 CLI 快速路径): 无 argparse 但含 `tools.*` 包导入的脚本也必须可自举。

    判据: 以脚本路径做 import-only 执行（`run_name != "__main__"`），不触发
    `if __name__ == "__main__"` 主逻辑，但会执行模块顶层代码与包导入。
    若缺少仓库根自举，会直接报 `No module named 'tools'`。

    覆盖范围与主守卫一致（顶层 + 全部子目录, 相对导入脚本除外）。子目录中
    无 argparse 的脚本多为包内模块（parsers/models/checker 等）, 它们以脚本
    路径独立执行并非真实调用方, 但含包绝对导入即意味着顶层自举缺失会在
    任何脚本路径加载时先行崩溃, 纳入守卫可防止自举契约随文件移动悄悄失效。
    """
    failures = []
    for candidate in sorted(SCRIPTS_DIR.rglob("*.py")):
        name = candidate.name
        rel = candidate.relative_to(REPO_ROOT).as_posix()
        if name.startswith("_") or candidate.parent == SCRIPTS_DIR and name in set(BOOTSTRAP_REQUIRED):
            continue
        if rel in RELATIVE_IMPORT_SCRIPTS:
            continue
        try:
            src = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not _has_pkg_import(src) or "argparse" in src:
            continue
        proc = subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-c",
                (f"import runpy,sys; runpy.run_path({str(candidate)!r}, run_name='__bootstrap_check__')"),
            ],
            capture_output=True,
            text=True,
            cwd=REPO_ROOT,
            timeout=60,
            check=False,
        )
        if "No module named 'tools'" in (proc.stderr + proc.stdout) or (
            proc.returncode != 0 and "ModuleNotFoundError" in proc.stderr and "tools" in proc.stderr
        ):
            failures.append(f"{rel}: {proc.stderr.strip().splitlines()[-1:]}")
    assert not failures, "以下无 argparse 且含 tools.* 导入的脚本无法以脚本路径完成顶层自举:\n" + "\n".join(failures)


def test_jcode_scripts_with_pkg_import_bootstrap_on_path() -> None:
    """兜底(`.jcode/scripts` 范围): 该目录下的含 `tools.*` 包绝对导入脚本, 同样必须能以脚本路径启动。

    与 tools/scripts 守卫同款判据 (ADR-079), 本轮 runner 修复后
    `tools/scripts/hooks/{misc,domain}_runner.py` 会以脚本路径子进程执行
    `.jcode/scripts/{governance-auditor,governance-docs-validator}.py`, 故
    将 `.jcode/scripts` 纳入"包导入即须自举"范围做守卫, 防止同类路径漂移复发。

    跳过无 argparse 的脚本(由 `--help` 判据不可用者) —— `.jcode/scripts` 当前
    无"包导入且无 argparse"的脚本(实测: 仅 governance-auditor.py 含包导入且带
    argparse), 故该子集为空; 若将来新增此类脚本, 需在此按 import-only
    判据补测，不得直接放宽为跳过。本守卫只看必要条件。
    """
    unbootstrapped = []

    for candidate in sorted((REPO_ROOT / ".jcode" / "scripts").glob("*.py")):
        name = candidate.name
        if name.startswith("_") or name in set(BOOTSTRAP_REQUIRED):
            continue
        try:
            src = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not _has_pkg_import(src) or "argparse" not in src:
            continue
        proc = _run_as_script(candidate.name, scripts_dir=candidate.parent)
        if proc.returncode != 0 or "No module named" in proc.stderr:
            detail = proc.stderr.strip().splitlines()[-1:]
            unbootstrapped.append(f"{candidate.parent.name}/{name}: {detail}")

    assert not unbootstrapped, (
        "以下 .jcode/scripts 脚本含 tools.* 包绝对导入却无法以脚本路径启动(ADR-079 要求自举):\n"
        + "\n".join(unbootstrapped)
    )
