# ADR-102: auto_fix 二级拆分补遗（核心混入拆至 300 行内、Any 守卫死代码清理，基线条目保持删除）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `_auto_fix_orchestrator_core.py`（314 → 238 行）再拆出单文件处理混入 `_auto_fix_orchestrator_apply.py`（104 行）；门面 `auto_fix.py`（127 → 129 行）`subprocess: Any` 精确化为 `ModuleType`；`ai_quality_gate` 删除死守卫 `_is_any_in_brackets`（`_ai_quality_gate_helpers.py` 45 → 40 行）

## 背景

ADR-101 完成编排器二级拆分后，远程 CI（run 48975327962）三红：基线防篡改、pre-commit、质量门禁。本地复现 `baseline recompute` 定位两处新增存量未入基线：

1. `_auto_fix_orchestrator_core.py` 314 行触发 `structure:文件超过 N 行`；
2. `auto_fix.py:20` 的 `subprocess: Any = subprocess` 触发 `type:使用 Any 类型`。

关键事实纠偏：行数上限的生效口径是 300 行（ADR-088：`rules_engine.max_lines_per_file` 默认 300，`ai_quality_gate.MAX_FILE_LINES` 转发同源），不是 ADR-099/100/101 沿用的 500 行口径。500 来自规则源 `max_file_length` 与 `constants.DEFAULT_THRESHOLDS`，但行数检查器读的键名是 `max_lines_per_file`，两键并存而前者从未接线。门面 127 行本就低于 300，删除其基线条目正确；问题在核心混入 314 行超限。结构测试侧 `universal-long-function` 与参数超限属规则引擎另一口径（`check_file`），不进基线计数（基线重算走 `ai_quality_gate.check_file` 七项检查），不构成本次阻塞。

另查明：上述两处问题在本地 `quality-gate --full` 下无法自动刷新基线——`_refresh_baseline_if_clean` 仅在过滤后零失败时合并刷新，而新增存量恰使过滤后失败，刷新永不触发，错误提示的「运行 quality-gate --full 刷新」是死路。处置必须回到代码本身。

## 决策

1. **核心混入再拆应用混入**：`_resolve_file_path`、`_apply_line_replacements`、`_apply_via_provider`、`_process_single_file` 迁入新模块 `_auto_fix_orchestrator_apply.py`（`_OrchestratorApplyMixin`，104 行），均为逐字搬移；迁移中删除区块曾多吃 `_group_actions_by_provider`（原 163-169 行），由 9 项定向测试失败定位后补回核心模块（该方法依赖核心的 `_find_provider_for_action`，归属核心）。门面组合类基类序为核心、应用、策略。应用混入对核心的互调（`_group_actions_by_provider` / `_generate_diff_from_content`）与 `backup` 属性以 `TYPE_CHECKING` 声明（ADR-101 决策 3 同形态）；核心对 `_process_single_file` 的声明同理补入其声明块。拆后核心 238 行、应用 104 行、门面 129 行、策略 81 行，全部 ≤300 行；
2. **门面注解精确化，不登记基线**：`subprocess: Any = subprocess` 改为 `subprocess: ModuleType = subprocess`（`types.ModuleType`）。该行本意是同名显式导出保 patch 面与类型可见，`Any` 只是占位；精确类型消除字面 `: Any` 检查触发，同时保持导出语义。拒绝按 `noqa` 豁免（会形成可仿效的检查后门），拒绝登记基线（新代码引入的问题应改代码而非进存量）。替换后 `baseline recompute` 一致：60 存量 / 49 文件，与 ADR-101 删条目后口径相同；
3. **删除死守卫**：`_ai_quality_gate_helpers._is_any_in_brackets` 实现为 `"import" in line and "Any" in line` 的子串判断——名不副实（与括号无关），且调用点 `_is_valid_type_issue` 已先以 `_is_import_line`（行首锚定正则）豁免导入行，其后该子串判断恒为否（除非行内别处含 import 字样）。全仓枚举确认零行受影响（非导入行中含 `: Any` 且含 import 子串者 0 行），故删除该守卫函数及其导入、调用点简化为 `return not _is_import_line(line)`。`from typing import (Any)` 多行导入由 `_is_import_line` 覆盖，行为不变（测试逐例验证：普通 `x: Any` 仍报、导入行不报、多行导入不报）；
4. **基线保持 ADR-101 删除态**：`auto_fix.py` 的 `structure` 条目已删，本补遗不新增任何基线条目（`baseline.json` 零改动）；`.jcode/baseline.json` 60 存量 / 49 文件与重算现状一致。

## 后果

- ✅ `baseline recompute` 通过（60 存量 / 49 文件一致），远程 CI 三红根因消除；门面基线条目删除态保持；
- ✅ 定向测试 211 项全过（原 130 项 + 执法 81 项）；mypy 六文件、ruff check/format 全净；
- ✅ 死守卫删除经全仓枚举证明零行为影响（0 行差异面），检查器逻辑收敛为单一导入行豁免；
- ⚠️ 300/500 双口径并存未在本步收敛：`max_file_length`（500，规则源与 `constants`）与 `max_lines_per_file`（300，行数检查器与门禁）键名漂移仍在。收敛涉及 49 文件基线全量重算与 GOVERNANCE 口径变更，另立决策，不混入拆分补遗；
- ⚠️ `_refresh_baseline_if_clean` 「零失败才刷新」与错误提示「跑 quality-gate --full 刷新」互相矛盾（新增存量永不触发刷新），属既有缺陷，本步绕过而未修；后续应修正提示或刷新条件，另行处理。

## 相关决策

- ADR-101：auto_fix 二级拆分（本 ADR 为其补遗，修正 500 行口径误判）
- ADR-100：auto_fix 一级拆分
- ADR-088：300 行棘轮（生效口径单源）
- ADR-091：门禁阈值单源（`MAX_FILE_LINES` 转发 `_extract_thresholds`）

## 验证

- 定向测试：`test_auto_fix_orchestrator` + `test_auto_fix_regex_contract` + `test_redos_guard_autofix` + `test_p1_2_auto_fix_dispatch` + `test_redos_structural_coverage` + `test_supply_runner_full` + `test_adg_cli_v2_e2e`（130 项）+ `test_enforcement` + `test_enforcement_supplement`（81 项）共 211 passed；
- `baseline recompute`：基线存量 60（49 文件）= 当前实际 60（49 文件），一致；
- `mypy`（门面与三混入及两门禁文件，共 6 文件）：Success；
- `ruff check` + `ruff format --check`（6 文件）：All checks passed；
- 冒烟：`check_type_patterns(auto_fix.py)` 零问题；`_resolve_subprocess() is af.subprocess` 为真；`__all__` 全可达；组合类 `__module__` 不变；
- 过程证据：删除区块多吃 `_group_actions_by_provider` 致 9 红（`AttributeError`），补回后全绿——区块删除须以方法清单逐项核对而非行号范围；
- 远程 CI：以推送后新 run 结果为准。
