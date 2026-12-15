"""adg_bootstrap 门面子模块清单（ADR-133 拆分）。"""

from __future__ import annotations

# 门面拆分子模块真源（ADR-100/101 auto_fix、ADR-108 quality_gate 同形态：
# 门面在目标环境经绝对导入 tools.scripts._* 加载，此前仅拷门面已成断链形态，
# 本批一并补齐两门面子模块；_dep_ 前缀副本仅作备份件，不被导入）
# _resolve_template.py：ADR-143 后 17 份解析器薄包装均绝对导入本模板，
# rules_engine 全量拷贝含各 _*_resolver，故模板必须随行（目标子进程测试守护）。
_FACADE_SUBMODULES = (
    "_auto_fix_models.py",
    "_auto_fix_provider_base.py",
    "_auto_fix_regex.py",
    "_auto_fix_tools.py",
    "_auto_fix_orchestrator_core.py",
    "_auto_fix_orchestrator_apply.py",
    "_auto_fix_orchestrator_strategies.py",
    "_quality_gate_models.py",
    "_quality_gate_baseline.py",
    "_quality_gate_exceptions.py",
    "_quality_gate_engine.py",
    "_quality_gate_engine_core.py",
    "_quality_gate_engine_gates.py",
    "_resolve_template.py",
)


__all__ = ["_FACADE_SUBMODULES"]
