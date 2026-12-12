"""SBOM 生成器 (从 supply_chain.py 拆分).

SBOMGenerator 类: 多语言依赖解析 (Python/npm/Cargo/Go/Maven/Gradle/Ruby/PHP/.NET).
由 supply_chain.py facade 统一 re-export.
"""

from __future__ import annotations

import json as json
import logging as logging
import re as re
from pathlib import Path as Path
from typing import Any as Any

from tools.scripts._sc_models import SBOM as SBOM
from tools.scripts._sc_models import Dependency as Dependency
from tools.scripts._sc_sbom_cargo_go import _SBOMCargoGoMixin
from tools.scripts._sc_sbom_collect import _SBOMCollectMixin
from tools.scripts._sc_sbom_javascript import _SBOMJavaScriptMixin
from tools.scripts._sc_sbom_others import _SBOMOthersMixin
from tools.scripts._sc_sbom_python import _SBOMPythonMixin

logger = logging.getLogger(__name__)

__all__ = [
    "Any",
    "Dependency",
    "Path",
    "SBOM",
    "SBOMGenerator",
    "json",
    "logger",
    "logging",
    "re",
]


# 说明（ADR-104 登记项）：SBOMGenerator 组合类在本门面定义以保
# __module__ == "tools.scripts._sc_sbom"；五域混入见 _sc_sbom_* 子模块。
# 直接从子模块导入混入类将缺其他域方法，消费须从本门面导入 SBOMGenerator。
class SBOMGenerator(
    _SBOMCollectMixin,
    _SBOMPythonMixin,
    _SBOMJavaScriptMixin,
    _SBOMCargoGoMixin,
    _SBOMOthersMixin,
):
    """SBOM 生成器"""
