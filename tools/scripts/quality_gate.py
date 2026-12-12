"""
质量门禁策略引擎（被调用的库，ADR-091）。

门禁编排唯一入口是 hooks_runner 的 quality-gate 命令；
本模块仅提供判定/报告能力（QualityGateEngine / run_quality_gate），
禁止在此新增编排入口。

核心功能:
- 基于配置的门禁规则评估
- 基线对比 (新增/已修复计数差)
- 例外管理 (申请/审批/过期)
- 多门禁模式 (PR/Release/Deploy)
- SARIF/JSON 输出

ADR-108: 巨型拆分（P2#2 波次，原 662 行）。本门面文件只做再导出：
报告模型真源在 _quality_gate_models，基线管理在 _quality_gate_baseline，
例外管理在 _quality_gate_exceptions，引擎由 _quality_gate_engine
（core 混入 + gates 混入）组合。门面保留 logger 真源、_bootstrap
双路引导与 run_quality_gate，行为与拆分前一致。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

# ADR-079: 统一路径引导 —— `python -m tools.scripts.X`（包上下文）与
# `python tools/scripts/X.py`（path[0]=tools/scripts）均由 _bootstrap 幂等补齐仓库根。
try:  # python -m tools.scripts.X (根已在 path)
    from tools.scripts import _bootstrap
except ModuleNotFoundError:  # python tools/scripts/X.py (path[0]=tools/scripts)
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._quality_gate_baseline import BaselineError as BaselineError  # noqa: E402
from tools.scripts._quality_gate_baseline import BaselineManager as BaselineManager  # noqa: E402
from tools.scripts._quality_gate_engine import QualityGateEngine as QualityGateEngine  # noqa: E402
from tools.scripts._quality_gate_exceptions import ExceptionManager as ExceptionManager  # noqa: E402
from tools.scripts._quality_gate_models import GateResult as GateResult  # noqa: E402
from tools.scripts._quality_gate_models import QualityGateReport as QualityGateReport  # noqa: E402
from tools.scripts.rules_engine.models import CheckResult  # noqa: E402

logger = logging.getLogger(__name__)

__all__ = [
    "BaselineError",
    "BaselineManager",
    "ExceptionManager",
    "GateResult",
    "QualityGateEngine",
    "QualityGateReport",
    "logger",
    "run_quality_gate",
]


def run_quality_gate(
    check_results: list[CheckResult],
    gate_name: str = "default",
    baseline: dict[str, Any] | None = None,
    output_format: str = "text",
    output_file: Path | None = None,
) -> QualityGateReport:
    """便捷函数: 运行质量门禁"""
    engine = QualityGateEngine()
    report = engine.evaluate(check_results, gate_name, baseline)

    # 输出
    if output_format == "json" and output_file:
        output_file.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    elif output_format == "sarif" and output_file:
        output_file.write_text(json.dumps(report.to_sarif(), indent=2))

    return report
