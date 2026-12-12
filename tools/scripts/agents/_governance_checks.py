"""治理审计检查实现 (ADR-090 自 governance_auditor 拆出, 结构限额)。

仅存放被拆出的检查逻辑; 公开面 (get_project_root 等补丁点、lint/full/main
等入口) 由 governance_auditor 以转发导入保留, 测试与生产代码的引用零改动。
"""

from __future__ import annotations

import argparse
import io
import re
import tokenize
from collections.abc import Callable
from pathlib import Path

from tools.scripts.agents._governance_patterns import UNSAFE_PATTERNS, UnsafePattern  # noqa: F401
from tools.scripts.hooks import tool_runner
from tools.scripts.language_registry import Language, ToolCategory, detect_language, list_supported_languages

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


def _excluded_names() -> set[str]:
    """读取排除集 (主模块定义为唯一真源, 以便测试 patch.object 可替换)。

    在调用点读取 tools.scripts.agents.governance_auditor._EXCLUDE_FROM_UNSAFE_AUDIT,
    因此对主模块属性的打桩即时生效; 本模块不用静态导入避免循环引用。
    """
    from tools.scripts.agents import governance_auditor as _ga

    return _ga._EXCLUDE_FROM_UNSAFE_AUDIT


def _out(*args: object) -> None:
    """输出: 经主模块 print 解析 (保留测试替换 ga.print 的捕获语义)。"""
    from tools.scripts.agents import governance_auditor as _ga

    _ga.print(*args)


def _sec(title: str) -> None:
    """章节标题: 经主模块 print_section 解析 (保留打桩语义)。"""
    from tools.scripts.agents import governance_auditor as _ga

    _ga.print_section(title)  # type: ignore[attr-defined]


def _chk(name: str, passed: bool, detail: str = "") -> None:
    """检查结果行: 经主模块 print_check 解析 (保留打桩语义)。"""
    from tools.scripts.agents import governance_auditor as _ga

    _ga.print_check(name, passed, detail)  # type: ignore[attr-defined]


def _root() -> Path:
    """项目根: 经主模块 get_project_root 解析 (保留 patch.object(ga, ...) 语义)。"""
    from tools.scripts.agents import governance_auditor as _ga

    return _ga.get_project_root()  # type: ignore[attr-defined]


# ── 治理层文档清单由 tools/scripts/_common.py 统一提供 (唯一真源) ──


def _check_unsafe_patterns(content: str, patterns: list[UnsafePattern], filepath: str = "") -> list[str]:
    """检查不安全模式，支持排除文件和排除模式。

    匹配只在真实代码片段上进行: 用 tokenize 剔除注释与字符串字面量
    后再逐行匹配。规范审计类工具的说明文字 (注释/文档字符串) 必然
    引用被禁模式的字面量, 全文或逐行正则都会自检误报 (ADR-090 入包
    后 _context_manager 与本函数 docstring 各命中一次即为实例)。
    tokenize 失败时回退跳过纯注释行, 宁可误报不可漏报。
    """
    risks = []
    filename = Path(filepath).name if filepath else ""
    code_lines = _code_lines(content)
    for item in patterns:
        if filename in item.exclude_files:
            continue
        if item.exclude_pattern and re.search(item.exclude_pattern, content):
            continue
        if any(re.search(item.pattern, line) for line in code_lines):
            risks.append(item.desc)
    return risks


def _code_lines(content: str) -> list[str]:
    """提取真实代码行: 剔除注释与字符串字面量, 失败时回退跳过纯注释行。"""
    fallback = [line for line in content.splitlines() if not line.lstrip().startswith("#")]
    try:
        toks = tokenize.generate_tokens(io.StringIO(content).readline)
        stream = (t for t in toks if t.type not in (tokenize.COMMENT, tokenize.STRING))
        return io.StringIO(tokenize.untokenize(stream)).read().splitlines() or fallback
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return fallback


def _parse_languages(lang_str: str) -> list[Language]:
    """解析逗号分隔的语言字符串（委托 tool_runner 单源实现）。"""
    return tool_runner._parse_languages(lang_str)


def _detect_project_languages(project_root: Path) -> list[Language]:
    """检测项目中使用的所有语言。

    扫描/计数委托 tool_runner._count_language_files（单源），
    本函数仅保留 GA 特有的 top-3 截断。
    """
    languages: list[Language] = []

    # Node 生态语言需要 package.json 作为工程化标志；
    # 否则散落的 .ts/.js（如编辑器扩展、构建产物）会因缺少
    # eslint/prettier/tsc 工具链而误报失败
    _node_ecosystem_languages = {Language.TYPESCRIPT, Language.JAVASCRIPT}
    has_package_json = (project_root / "package.json").exists()

    # 1. 通过配置文件检测主要语言
    main_lang = detect_language(project_root)
    if main_lang and not (main_lang in _node_ecosystem_languages and not has_package_json):
        languages.append(main_lang)

    # 2. 扫描所有扩展名，统计语言分布（单源在 tool_runner）
    ext_counts = tool_runner._count_language_files(project_root)

    # 按文件数排序，仅纳入占比显著的语言（保留 top-3 截断）
    total = sum(ext_counts.values())
    for lang in sorted(ext_counts, key=lambda k: ext_counts.get(k, 0), reverse=True)[:3]:
        if lang in languages:
            continue
        count = ext_counts.get(lang, 0)
        if count >= 50 or (total > 0 and count / total >= 0.2):
            languages.append(lang)

    return languages


def _run_tool_for_language(
    language: Language,
    category: ToolCategory,
    project_root: Path,
    check_only: bool = False,
) -> tuple[bool, str]:
    """运行单语言工具（委托 tool_runner 单源实现）。

    超时由 tool_runner._timeout_for_category 按 [tool.adg].timeouts 配置驱动，
    不再硬编码 600s。保留模块级函数以便测试 monkeypatch 补丁点。
    """
    return tool_runner._run_tool_for_language(language, category, project_root, check_only=check_only)


def _run_check_for_languages(
    languages: list[Language],
    category: ToolCategory,
    project_root: Path,
    check_only: bool = False,
) -> tuple[bool, str]:
    """为多个语言运行检查（调用模块级 _run_tool_for_language，保留补丁点）。"""
    all_passed = True
    outputs = []
    for lang in languages:
        passed, output = _run_tool_for_language(lang, category, project_root, check_only)
        all_passed = all_passed and passed
        outputs.append(output)
    return all_passed, "\n".join(outputs)


def _make_language_check(
    name: str, section: str, category: ToolCategory, check_only: bool = False
) -> Callable[[str | None], bool]:
    """工厂化语言检查函数 (lint/format/typecheck/test/security 共用逻辑)。"""

    def run(lang: str | None = None) -> bool:
        _sec(section)
        root = _root()
        if lang:
            languages = _parse_languages(lang)
        else:
            languages = _detect_project_languages(root)
        if not languages:
            _out("⚠️  未检测到支持的语言，默认使用 Python")
            languages = [Language.PYTHON]
        passed, output = _run_check_for_languages(languages, category, root, check_only=check_only)
        _chk(name, passed, output)
        return passed

    return run


lint = _make_language_check("lint", "Lint 检查", ToolCategory.LINT, check_only=True)
format_check = _make_language_check("format", "Format 检查", ToolCategory.FORMAT, check_only=True)
typecheck = _make_language_check("typecheck", "类型检查", ToolCategory.TYPECHECK)
test = _make_language_check("test", "测试套件", ToolCategory.TEST)
security = _make_language_check("security", "安全扫描", ToolCategory.SECURITY)


def _full_languages(lang: str | None) -> list[Language]:
    """解析 full 的语言集合; 无语言时回退 Python 并提示。"""
    languages = _parse_languages(lang) if lang else _detect_project_languages(_root())
    if not languages:
        _out("⚠️  未检测到支持的语言，默认使用 Python")
        return [Language.PYTHON]
    return languages


def _full_checks(lang: str | None) -> list[tuple[str, Callable[[], bool]]]:
    """构建并行检查表; 全部经主模块属性解析 (含本模块 lint 等), 与原单文件模块内互引等价。"""
    from tools.scripts.agents import governance_auditor as _ga

    return [
        ("Lint", lambda: _ga.lint(lang)),
        ("Format", lambda: _ga.format_check(lang)),
        ("Type Check", lambda: _ga.typecheck(lang)),
        ("Test", lambda: _ga.test(lang)),
        ("Security", lambda: _ga.security(lang)),
        ("Governance Docs", _ga.validate_governance_docs),
        ("AI-SDLC Compliance", _ga.check_ai_sdlc_compliance),
        ("AI Quality Gate", _ga.ai_quality_gate),
    ]


def full(lang: str | None = None) -> int:
    """运行完整治理审计 - 并行化执行无依赖检查"""
    from concurrent.futures import ThreadPoolExecutor

    _sec("🚀 完整治理审计 (v3.1 - 并行化)")
    languages = _full_languages(lang)
    _out(f"检测语言: {', '.join(lang.value for lang in languages)}")
    checks = _full_checks(lang)

    failed: list[str] = []
    with ThreadPoolExecutor(max_workers=min(len(checks), 4)) as executor:
        name_to_future = {name: executor.submit(func) for name, func in checks}
        for name, _ in checks:
            future = name_to_future[name]
            try:
                if not future.result():
                    failed.append(name)
            except Exception as e:  # noqa: BLE001 -- 线程池检查项为外部边界，失败记失败名继续
                failed.append(f"{name} (异常: {e})")

    _sec("审计结果")
    if failed:
        _out(f"❌ 失败: {', '.join(failed)}")
        return len(failed)
    else:
        _out("✅ 所有检查通过")
        return 0


def main(argv: list[str] | None = None) -> int:
    """解析 action 并分派，返回退出码; argv 缺省取 sys.argv[1:]。"""
    parser = argparse.ArgumentParser(
        description="治理审计员 - 多语言支持",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
支持的语言: {", ".join(lang.value for lang in list_supported_languages())}

Actions:
  lint [--lang LANG]              运行 lint 检查
  format [--lang LANG]            运行 format 检查
  typecheck [--lang LANG]         运行类型检查
  test [--lang LANG]              运行测试套件
  security [--lang LANG]          运行安全扫描
  validate-governance-docs        验证治理文档
  check-ai-sdlc-compliance        检查 AI-SDLC 合规性
  audit-hallucination-risks       审计幻觉风险
  ai-quality-gate                 运行 AI 代码质量门禁
  full [--lang LANG]              运行完整审计
        """,
    )
    parser.add_argument("action", nargs="?", help="要执行的动作")
    parser.add_argument("--lang", help="逗号分隔的语言列表 (如: python,typescript)")

    args = parser.parse_args(argv)
    from tools.scripts.agents import governance_auditor as _ga

    if not args.action:
        parser.print_help()
        return 1

    action_map: dict[str, Callable[[], int]] = {
        "lint": lambda: 0 if _ga.lint(args.lang) else 1,
        "format": lambda: 0 if _ga.format_check(args.lang) else 1,
        "typecheck": lambda: 0 if _ga.typecheck(args.lang) else 1,
        "test": lambda: 0 if _ga.test(args.lang) else 1,
        "security": lambda: 0 if _ga.security(args.lang) else 1,
        "validate-governance-docs": lambda: 0 if _ga.validate_governance_docs() else 1,
        "check-ai-sdlc-compliance": lambda: 0 if _ga.check_ai_sdlc_compliance() else 1,
        "audit-hallucination-risks": lambda: 0 if _ga.audit_hallucination_risks() else 1,
        "ai-quality-gate": lambda: 0 if _ga.ai_quality_gate() else 1,
        "full": lambda: full(args.lang),
    }

    if args.action in action_map:
        return action_map[args.action]()
    _out(f"❌ 未知 action: {args.action}")
    _out(f"可用 actions: {', '.join(action_map.keys())}")
    return 1
