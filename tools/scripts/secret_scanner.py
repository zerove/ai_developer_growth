"""
Secret 扫描模块

集成 gitleaks, trufflehog, detect-secrets
支持工作区、Git 历史、PR diff、容器镜像扫描

ADR-103 模式拆分：门面仅再导出三类、scan_secrets 与原导入名（供
TYPE_CHECKING 回引与既有消费面导入不变）；类定义与方法体逐字迁入
_secret_scanner_finding/_secret_scanner_result/_secret_scanner_tools/
_secret_scanner_scanner 子模块，跨类构造点经门面解析器
（_secret_scanner_resolver）读取门面当前属性，普通全局引用为未替换时
的等价路径。_SECRET_SCANNER 注释与符号别名保全见子模块 docstring。
"""

from __future__ import annotations

import json as json
import logging as logging
import subprocess as subprocess
import tempfile as tempfile
from dataclasses import dataclass as dataclass
from dataclasses import field as field
from pathlib import Path as Path
from typing import Any as Any

from tools.scripts._secret_scanner_finding import SecretFinding as SecretFinding
from tools.scripts._secret_scanner_helpers import (
    _count_scanned_files as _count_scanned_files,
)
from tools.scripts._secret_scanner_helpers import (
    _deduplicate_findings as _deduplicate_findings,
)
from tools.scripts._secret_scanner_helpers import (
    _run_tool as _run_tool,
)
from tools.scripts._secret_scanner_result import SecretScanResult as SecretScanResult
from tools.scripts._secret_scanner_scanner import _SecretScannerCoreMixin
from tools.scripts._secret_scanner_scanner import scan_secrets as scan_secrets

logger = logging.getLogger(__name__)


class SecretScanner(_SecretScannerCoreMixin):
    """秘钥扫描器"""


__all__ = [
    "Any",
    "Path",
    "SecretFinding",
    "SecretScanResult",
    "SecretScanner",
    "_count_scanned_files",
    "_deduplicate_findings",
    "_run_tool",
    "dataclass",
    "field",
    "json",
    "logger",
    "logging",
    "scan_secrets",
    "subprocess",
    "tempfile",
]
