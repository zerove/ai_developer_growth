"""质量门禁引擎组合类（ADR-108 拆分自 quality_gate.py）。

QualityGateEngine 由评估核心混入与门禁规则混入组合而成，方法体逐字
搬移自原 quality_gate.py、类内原相对序不变；门面 quality_gate.py 再导出。
"""

from __future__ import annotations

from tools.scripts._quality_gate_engine_core import _EngineCoreMixin
from tools.scripts._quality_gate_engine_gates import _EngineGatesMixin


class QualityGateEngine(_EngineCoreMixin, _EngineGatesMixin):
    """质量门禁引擎"""

    pass
