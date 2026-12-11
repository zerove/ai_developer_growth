"""治理专有检查 (ADR-090 自 _governance_checks 再拆, 结构限额)。

仅存放治理层独有检查 (文档验证/AI-SDLC 合规/幻觉风险审计/AI 质量门禁入口);
语言工具检查仍在 _governance_checks, 公开面由 governance_auditor 转发保留。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


def _excluded_names() -> set[str]:
    """读取排除集 (主模块定义为唯一真源, 以便测试 patch.object 可替换)。"""
    from tools.scripts.agents import governance_auditor as _ga

    return _ga._EXCLUDE_FROM_UNSAFE_AUDIT


def _ga_module() -> object:
    """主模块 (转发公开面与补丁点真源): 打桩经此模块属性即时生效。"""
    from tools.scripts.agents import governance_auditor as _ga

    return _ga


def _root() -> Path:
    """项目根: 经主模块 get_project_root 解析 (保留 patch.object(ga, ...) 语义)。"""
    return _ga_module().get_project_root()  # type: ignore[attr-defined]


def _out(*args: object) -> None:
    """输出: 经主模块 print 解析 (保留测试替换 ga.print 的捕获语义)。"""
    _ga_module().print(*args)  # type: ignore[attr-defined]


def _sec(title: str) -> None:
    """章节标题: 经主模块 print_section 解析 (保留打桩语义)。"""
    _ga_module().print_section(title)  # type: ignore[attr-defined]


def _chk(name: str, passed: bool, detail: str = "") -> None:
    """检查结果行: 经主模块 print_check 解析 (保留打桩语义)。"""
    _ga_module().print_check(name, passed, detail)  # type: ignore[attr-defined]


def _run(cmd: list[str]) -> tuple[int, str]:
    """命令执行: 经主模块 run_command 解析 (保留 patch.object(ga, ...) 语义)。"""
    return _ga_module().run_command(cmd)  # type: ignore[attr-defined]


from tools.scripts.agents._governance_checks import _check_unsafe_patterns  # noqa: E402
from tools.scripts.agents._governance_patterns import UNSAFE_PATTERNS  # noqa: E402


def validate_governance_docs() -> bool:
    """验证15个治理层文档格式完整性。

    统一入口: 委托 governance-docs-validator（唯一实现，避免重复逻辑漂移）。
    """
    _sec("治理文档验证")
    validator_script = _PROJECT_ROOT / ".jcode" / "scripts" / "governance-docs-validator.py"
    code, output = _run([sys.executable, str(validator_script), "validate"])
    if output.strip():
        _out(output.strip())
    return bool(code == 0)


def check_ai_sdlc_compliance() -> bool:
    """检查 AI-SDLC 合规性"""
    _sec("AI-SDLC 合规检查")
    issues: list[str] = []
    root = _root()

    # CI/CD 配置
    ci_path = root / ".github" / "workflows" / "ci.yml"
    if ci_path.exists():
        ci_content = ci_path.read_text(encoding="utf-8")
        for job in ["pre-commit", "lint", "type-check", "test"]:
            if job not in ci_content:
                issues.append(f"CI/CD missing job: {job}")
    else:
        issues.append("CI/CD configuration not found")

    # pytest 配置
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        if "pytest" not in pyproject.read_text(encoding="utf-8"):
            issues.append("pytest not configured in pyproject.toml")
    else:
        issues.append("pyproject.toml not found")

    # pre-commit 配置
    if not (root / ".pre-commit-config.yaml").exists():
        issues.append("pre-commit configuration not found")

    passed = len(issues) == 0
    _chk("AI-SDLC 合规", passed)
    if issues:
        for issue in issues:
            _out(f"  - {issue}")
    return passed


def audit_hallucination_risks() -> bool:
    """审计幻觉风险"""
    _sec("幻觉风险审计")
    risks = _scan_unsafe_code_risks() + _scan_doc_absolute_claims()

    passed = len(risks) == 0
    _chk(f"幻觉风险 ({len(risks)} 个)", passed)
    if risks:
        for risk in risks[:20]:
            _out(f"  - {risk}")
        if len(risks) > 20:
            _out(f"  ... 还有 {len(risks) - 20} 个风险")
    return passed


def _scan_unsafe_code_risks() -> list[str]:
    """扫描 tools/scripts 下的不安全代码模式（排除工具定义文件）"""
    risks: list[str] = []
    root = _root()
    for py_file in (root / "tools" / "scripts").rglob("*.py"):
        if py_file.name in _excluded_names():
            continue
        content = py_file.read_text(encoding="utf-8")
        file_risks = _check_unsafe_patterns(content, UNSAFE_PATTERNS, py_file.name)
        for risk in file_risks:
            rel = py_file.relative_to(root)
            risks.append(f"{rel}: {risk}")
    return risks


def _scan_doc_absolute_claims() -> list[str]:
    """扫描 docs/efficiency 下的文档绝对化声明"""
    abs_patterns = [
        (r"永远\s*100%", "永远100%"),
        (r"绝对\s*100%", "绝对100%"),
        (r"保证\s*100%", "保证100%"),
        (r"从不\s*100%", "从不100%"),
        (r"永远", "永远"),
        (r"绝对(?!化)", "绝对"),
        (r"从不", "从不"),
    ]
    risks: list[str] = []
    root = _root()
    for md_file in (root / "docs" / "efficiency").rglob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        for line_num, line in enumerate(content.split("\n"), 1):
            if _is_doc_skippable_line(line):
                continue
            rel = md_file.relative_to(root)
            risks.extend(
                f"{rel}:{line_num}: 绝对化声明 '{desc}'" for desc in _match_doc_absolute_claims(line, abs_patterns)
            )
    return risks


def _is_doc_skippable_line(line: str) -> bool:
    """是否跳过标题/代码块/表格/箭头行"""
    stripped = line.strip()
    return (
        stripped.startswith("#") or stripped.startswith("```") or stripped.startswith("|") or stripped.startswith("←")
    )


def _match_doc_absolute_claims(line: str, abs_patterns: list[tuple[str, str]]) -> list[str]:
    """返回行内命中的绝对化声明描述（含例外/除非的声明不报告）"""
    matches = []
    for pat, desc in abs_patterns:
        if re.search(pat, line) and "例外" not in line and "除非" not in line:
            matches.append(desc)
    return matches


def ai_quality_gate() -> bool:
    """运行 AI 代码质量门禁 (整合 ai_quality_gate.py)"""
    _sec("🛡️ AI 代码质量门禁")
    root = _root()
    script = root / "tools" / "scripts" / "ai_quality_gate.py"
    if not script.exists():
        _out(f"⚠️  未找到 {script}")
        return True  # 非阻断
    cmd = [
        sys.executable,
        "-m",
        "tools.scripts.ai_quality_gate",
        "--check-annotation",
        "--check-security",
        "--check-patterns",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=root, timeout=300)
    passed = result.returncode == 0
    _chk("人工智能质量门禁", passed, result.stdout + result.stderr)
    return passed
