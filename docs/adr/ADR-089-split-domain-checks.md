# ADR-089: 拆分 hooks/domain_checks.py 以落实单文件 300 行限制

**状态**: 接受
**日期**: 2026-12-01
**影响范围**: `tools/scripts/hooks/domain_checks.py`、`tools/scripts/hooks/baseline.py`、`tools/scripts/hooks/baseline_ratchet.py`、`tools/scripts/hooks/quality_gate_checks.py`、`tools/scripts/hooks/governance_audit.py`、`.jcode/baseline.json`、`docs/adr/ADR.md`、`README.md`

## 背景

ADR-088 将“单文件 ≤300 行”以 baseline 棘轮接入 `quality-gate`，冻结了 82 个存量超限文件。`tools/scripts/hooks/domain_checks.py` 是其中之一（867 行），同时承担四类职责：

1. 质量基线的加载、保存、校验与过期条目清理；
2. 基线棘轮（存量豁免、只紧不松刷新）；
3. `quality-gate` 的文件收集、检查选择、输出格式化与运行历史记录；
4. `governance-audit` 检查构造/执行、索引子进程校验、架构图与 PR review。

职责混杂使该模块成为改动热点，也违反 ADR-088 的增量拆分方向。

## 决策

1. **按职责拆为 4 个新模块**，`domain_checks.py` 仅保留编排函数与向后兼容 re-export：
   - `hooks/baseline.py`：基线读写、结构校验、过期条目清理、`_resolve_baseline_path`；
   - `hooks/baseline_ratchet.py`：`_filter_file_against_baseline` / `_apply_baseline_ratchet` / `_refresh_baseline_if_clean`；
   - `hooks/quality_gate_checks.py`：`_collect_checkable_files` / `_determine_checks` / `_format_output` / `_record_run_history` 等；
   - `hooks/governance_audit.py`：`_build_governance_checks` / `_run_governance_checks` / `run_pr_review` / `run_arch_graph`。
2. **保留 monkeypatch 语义**：`run_quality_gate`、`run_governance_audit`、`_load_governance_auditor`、`_check_index_subprocess` 仍在 `domain_checks`。`_check_index_subprocess` 通过 `check_index_fn` 参数注入 `_build_governance_checks`，使 `patch("tools.scripts.hooks.domain_checks.subprocess.run")` 继续生效；否则测试会退化为真实子进程调用（非隔离、可能受仓库状态影响）。
3. **re-export 历史符号**：`domain_checks.__all__` 保留原有 30 个名字，外部 `from tools.scripts.hooks.domain_checks import X` 无需修改。
4. **移除失效 baseline 条目**：拆分后 `domain_checks.py` 为 269 行，按 ADR-088 从 `.jcode/baseline.json` 删除其文件行数条目；`baseline recompute` 校验基线不再高于实际。

## 后果

- ✅ `domain_checks.py` 867 → 269 行；新增模块分别为 238 / 107 / 207 / 167 行，全部 ≤300。
- ✅ `quality-gate --path tools/scripts`：224 passed / 0 failed；baseline 豁免 80 个存量问题（104 个问题 / 87 文件）。
- ✅ `baseline recompute` 与现状一致（104 / 87），棘轮只紧不松。
- ✅ `tests/test_domain_and_incremental_checks.py`、`tests/test_gate_hardening.py`、`tests/test_baseline_schema_isolation.py` 全部通过；`ruff` + `mypy` 干净。
- ⚠️ 其余 81 个存量超限文件仍需按 ADR-088 逐个拆分；本 ADR 只处理其中最大的 `domain_checks.py`。
