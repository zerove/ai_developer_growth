"""Hooks runner: exception / dep-graph / install-hooks / learn / db / dashboard 命令域。

从 hooks_runner.py 拆出（P2-1 第二刀），由原模块 import 转发保持入口兼容。
ADR-103 门面：本模块仅再导出各 _misc_runner_* 子模块的真源符号与可 patch 的
供应商符号，不再定义业务逻辑；函数体逐字保留于真源子模块，patch 面调用点
经 _misc_runner_resolver 门面解析到达本模块当前属性。
"""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import subprocess
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

from tools.scripts.dependency_graph import (
    CircularDependency,
    DependencyConflict,
    DependencyGraph,
    analyze_dependency_graph,
)
from tools.scripts.exception_manager import (
    EnhancedExceptionManager,
    ExceptionStatus,
    create_enhanced_manager,
)
from tools.scripts.hooks._misc_runner_dep_graph import (
    _dep_graph_analyze,
    _dep_graph_build,
    _dep_graph_circular,
    _dep_graph_conflicts,
    _dep_graph_export,
    _dep_graph_impact,
    _emit_or_write,
    _handle_dep_graph,
    _load_sbom_file,
)
from tools.scripts.hooks._misc_runner_exception import (
    _exception_check_expirations,
    _exception_list,
    _exception_request,
    _exception_review,
    _exception_sync_gitops,
    _handle_exception,
    _make_exception_manager,
    _to_rfc3339,
    _write_exception_list_json,
)
from tools.scripts.hooks._misc_runner_handlers import (
    _close_store_quietly,
    _handle_dashboard,
    _handle_db_maintain,
    _handle_docs_validate,
    _handle_install_hooks,
    _handle_learn,
)
from tools.scripts.supply_chain import SBOM, SupplyChainScanner

logger = logging.getLogger(__name__)

__all__ = [
    "Any",
    "CircularDependency",
    "DependencyConflict",
    "DependencyGraph",
    "EnhancedExceptionManager",
    "ExceptionStatus",
    "Path",
    "SBOM",
    "SupplyChainScanner",
    "_close_store_quietly",
    "_dep_graph_analyze",
    "_dep_graph_build",
    "_dep_graph_circular",
    "_dep_graph_conflicts",
    "_dep_graph_export",
    "_dep_graph_impact",
    "_emit_or_write",
    "_exception_check_expirations",
    "_exception_list",
    "_exception_request",
    "_exception_review",
    "_exception_sync_gitops",
    "_handle_dashboard",
    "_handle_db_maintain",
    "_handle_dep_graph",
    "_handle_docs_validate",
    "_handle_exception",
    "_handle_install_hooks",
    "_handle_learn",
    "_load_sbom_file",
    "_make_exception_manager",
    "_to_rfc3339",
    "_write_exception_list_json",
    "analyze_dependency_graph",
    "argparse",
    "create_enhanced_manager",
    "datetime",
    "json",
    "logger",
    "logging",
    "subprocess",
    "suppress",
    "sys",
]
