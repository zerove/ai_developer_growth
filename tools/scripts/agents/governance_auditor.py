#!/usr/bin/env python3
"""
jcode Skill Runner - 治理审计员 (v3.0 - 多语言支持)

重构版: 语言工具执行/语言检测委托 tools/scripts/hooks/tool_runner.py 单源实现
（超时由 [tool.adg].timeouts 配置驱动），本脚本仅保留治理层独有检查。
所有子检查返回 bool 而非直接 sys.exit，由 main() 统一处理退出码。

用法:
    python .jcode/scripts/governance-auditor.py lint [--lang python|typescript|...]
    python .jcode/scripts/governance-auditor.py format [--lang python|...]
    python .jcode/scripts/governance-auditor.py typecheck [--lang python|...]
    python .jcode/scripts/governance-auditor.py test [--lang python|...]
    python .jcode/scripts/governance-auditor.py security [--lang python|...]
    python .jcode/scripts/governance-auditor.py validate-governance-docs
    python .jcode/scripts/governance-auditor.py check-ai-sdlc-compliance
    python .jcode/scripts/governance-auditor.py audit-hallucination-risks
    python .jcode/scripts/governance-auditor.py ai-quality-gate
    python .jcode/scripts/governance-auditor.py full [--lang python,typescript]
"""

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# 输出兼容别名: 测试以 ga.print = lambda... 替换捕获输出 (原单文件时模块内 print 即此名);
# 实现已拆入子模块, 子模块经本模块属性解析输出, 故此处须显式绑定 builtins.print。
print = globals().get("print", __builtins__["print"] if isinstance(__builtins__, dict) else __builtins__.print)  # noqa: A001,F821


# Files to exclude from unsafe pattern audit (tool definition files, not user code)
_EXCLUDE_FROM_UNSAFE_AUDIT = {
    "auto_fix.py",
    "fix_heuristics.py",
    "generate_fixes.py",
    "hallucination_detector.py",
    "_hallucination_patterns.py",
    "ide_rules_sync.py",
}
# ── 检查实现已按职责拆分 (ADR-090 结构限额), 主模块仅转发导入保留公开面 ──
# 语言工具检查真源: _governance_checks; 治理专有检查真源: _governance_domain_checks;
# 不安全模式表真源: _governance_patterns。测试以 patch.object(ga, ...) 打桩的
# get_project_root/print_check/print_section/run_command 见下 (与实现模块同名转发)。
from tools.scripts._common import get_project_root, print_check, print_section, run_command  # noqa: E402,F401
from tools.scripts.agents import _governance_checks as _checks  # noqa: E402,F401
from tools.scripts.agents import _governance_domain_checks as _domain_checks  # noqa: E402,F401
from tools.scripts.agents._governance_checks import (  # noqa: E402,F401
    _check_unsafe_patterns,
    _detect_project_languages,
    _make_language_check,
    _parse_languages,
    _run_check_for_languages,
    _run_tool_for_language,
    format_check,
    full,
    lint,
    main,
    security,
    test,
    typecheck,
)
from tools.scripts.agents._governance_domain_checks import (  # noqa: E402,F401
    _is_doc_skippable_line,
    _match_doc_absolute_claims,
    _scan_doc_absolute_claims,
    _scan_unsafe_code_risks,
    ai_quality_gate,
    audit_hallucination_risks,
    check_ai_sdlc_compliance,
    validate_governance_docs,
)
from tools.scripts.agents._governance_patterns import UNSAFE_PATTERNS, UnsafePattern  # noqa: E402,F401
from tools.scripts.language_registry import list_supported_languages  # noqa: E402,F401

__all__ = [
    "UNSAFE_PATTERNS",
    "UnsafePattern",
    "_check_unsafe_patterns",
    "_detect_project_languages",
    "_is_doc_skippable_line",
    "_make_language_check",
    "_match_doc_absolute_claims",
    "_parse_languages",
    "_run_check_for_languages",
    "_run_tool_for_language",
    "_scan_doc_absolute_claims",
    "_scan_unsafe_code_risks",
    "ai_quality_gate",
    "audit_hallucination_risks",
    "check_ai_sdlc_compliance",
    "format_check",
    "full",
    "lint",
    "main",
    "security",
    "test",
    "typecheck",
    "validate_governance_docs",
]

if __name__ == "__main__":
    raise SystemExit(main())
