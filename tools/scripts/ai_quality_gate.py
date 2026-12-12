#!/usr/bin/env python3  # [AI-GEN]
"""
AI 代码质量门禁脚本 - 重构版

使用 rules_engine 模块化检查引擎，替代原有的重复代码。
集成所有 AI 代码质量检查的统一入口。

用法:
    python ai_quality_gate.py --full              # 运行所有检查
    python ai_quality_gate.py --check-annotation  # 只检查标注
    python ai_quality_gate.py --check-security    # 只检查安全
    python ai_quality_gate.py --check-patterns    # 只检查反模式

ADR-105: 巨型拆分（P2#2 波次，原 644 行）。本门面文件只做再导出：实现与常量
真源拆入同包子模块，常量真源为 _ai_quality_gate_core（MAX_FILE_LINES 按
ADR-091 转发 rules_engine 阈值），五项检查在 _ai_quality_gate_checks，
收集过滤在 _ai_quality_gate_collect，输出打印在 _ai_quality_gate_output。
门面保留全部 23 个函数与 5 个常量的命名空间可达性，行为与拆分前一致。
"""

from __future__ import annotations

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

# ADR-105: 子模块真源再导出（23 函数 + 5 常量），显式 __all__ 满足门禁。
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    _build_security_patterns as _build_security_patterns,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    _find_function_end as _find_function_end,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    _is_valid_security_match as _is_valid_security_match,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    _is_valid_type_issue as _is_valid_type_issue,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    check_annotation as check_annotation,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    check_error_patterns as check_error_patterns,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    check_security_patterns as check_security_patterns,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    check_structure_patterns as check_structure_patterns,
)
from tools.scripts._ai_quality_gate_checks import (  # noqa: E402
    check_type_patterns as check_type_patterns,
)
from tools.scripts._ai_quality_gate_collect import (  # noqa: E402
    _collect_files as _collect_files,
)
from tools.scripts._ai_quality_gate_collect import (  # noqa: E402
    _collect_path_files as _collect_path_files,
)
from tools.scripts._ai_quality_gate_collect import (  # noqa: E402
    _determine_checks as _determine_checks,
)
from tools.scripts._ai_quality_gate_collect import (  # noqa: E402
    _filter_excluded as _filter_excluded,
)
from tools.scripts._ai_quality_gate_collect import (  # noqa: E402
    _parse_args as _parse_args,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    _ALL_CHECKS as _ALL_CHECKS,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    _DEFAULT_CHECKS as _DEFAULT_CHECKS,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    _FILE_EXTENSIONS as _FILE_EXTENSIONS,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    _SUPPORTED_SUFFIXES as _SUPPORTED_SUFFIXES,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    MAX_FILE_LINES as MAX_FILE_LINES,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    _build_file_not_found as _build_file_not_found,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    _run_check_dispatch as _run_check_dispatch,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    check_file as check_file,
)
from tools.scripts._ai_quality_gate_core import (  # noqa: E402
    main as main,
)
from tools.scripts._ai_quality_gate_helpers import (  # noqa: E402
    _is_in_string as _is_in_string,
)
from tools.scripts._ai_quality_gate_helpers import (  # noqa: E402
    _process_string_char as _process_string_char,
)
from tools.scripts._ai_quality_gate_output import (  # noqa: E402
    _compute_result_counts as _compute_result_counts,
)
from tools.scripts._ai_quality_gate_output import (  # noqa: E402
    _print_json_results as _print_json_results,
)
from tools.scripts._ai_quality_gate_output import (  # noqa: E402
    _print_results as _print_results,
)
from tools.scripts._ai_quality_gate_output import (  # noqa: E402
    _print_text_results as _print_text_results,
)
from tools.scripts._ai_quality_gate_output import (  # noqa: E402
    _run_checks as _run_checks,
)

__all__ = [
    "MAX_FILE_LINES",
    "_ALL_CHECKS",
    "_DEFAULT_CHECKS",
    "_FILE_EXTENSIONS",
    "_SUPPORTED_SUFFIXES",
    "_build_file_not_found",
    "_build_security_patterns",
    "_collect_files",
    "_collect_path_files",
    "_compute_result_counts",
    "_determine_checks",
    "_filter_excluded",
    "_find_function_end",
    "_is_in_string",
    "_is_valid_security_match",
    "_is_valid_type_issue",
    "_parse_args",
    "_process_string_char",
    "_print_json_results",
    "_print_results",
    "_print_text_results",
    "_run_check_dispatch",
    "_run_checks",
    "check_annotation",
    "check_error_patterns",
    "check_file",
    "check_security_patterns",
    "check_structure_patterns",
    "check_type_patterns",
    "main",
]


if __name__ == "__main__":
    main()
