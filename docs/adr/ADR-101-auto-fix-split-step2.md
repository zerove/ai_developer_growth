# ADR-101: auto_fix 二级拆分（编排器 core/strategies 混入 + 门面收缩至 127 行，删基线条目）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/auto_fix.py`（451 行，ADR-100 一级拆分后）二级拆分：`AutoFixOrchestrator` 的计划/分发/自动执行/回归测试路径迁入 `_auto_fix_orchestrator_core.py`（314 行，`_OrchestratorCoreMixin`），交互确认与批量 PR 策略迁入 `_auto_fix_orchestrator_strategies.py`（81 行，`_OrchestratorStrategiesMixin`）；门面收缩至 127 行仅保留再导出、工厂函数与组合类定义；删除 `.jcode/baseline.json` 中 `tools/scripts/auto_fix.py` 超限条目

## 背景

ADR-100 已完成 `auto_fix.py` 957 → 451 行的一级拆分（模型/Provider 四真源模块），并预告编排器二级拆分与基线条目删除另行提交。剩余 451 行门面中，`AutoFixOrchestrator` 约 330 行仍居门面：含 `__init__` 状态建立、`create_plan` 计划构建、`execute_plan` 策略分发（干跑/交互/批量 PR/自动四路）、单文件处理与行替换、Provider 分组、diff 生成与回归测试触发。按文件行数棘轮（ADR-088，上限 500 行）门面已达标，但编排器本体未拆，且 `.jcode/baseline.json` 中 `tools/scripts/auto_fix.py: 文件超过 N 行` 条目仍在——条目与门面实际状态脱节，治理审计「固定」会将其检出为误报噪音。二级拆分必须在不改动任何行为语义、导入路径与 patch 面（补丁替换面）的前提下完成。

实测约束（二级拆分设计点，逐项核实）：

1. **策略分发面**：`execute_plan` 按 `FixStrategy` 四路分发，`INTERACTIVE` 与 `BATCH_PR` 路径调用 `_execute_interactive` / `_execute_batch_pr`；`_execute_auto` 又被交互路径回调用作安全级别内自动应用。两组方法互调，拆分不能简单按调用图切开，必须以混入（mixin）组合共享 `self` 状态；
2. **patch 面**：`tests/test_auto_fix_orchestrator.py` 五处 `patch("tools.scripts.auto_fix.subprocess.run")`。该补丁替换路径解析到门面的 `subprocess` 属性（即真实 `subprocess` 模块对象）再替换其 `run` 属性——同一模块对象，故工具侧 `_auto_fix_tools._run_tool` 的函数内 `import subprocess` 同样可见。回归测试路径 `_run_regression_tests` 若改为核心模块内普通导入，则测试替换门面属性不再影响其解析结果，必须经门面属性动态解析（与 ADR-100 决策 3 守卫解析同构）；
3. **类身份**：`AutoFixOrchestrator.__module__` 须仍为 `tools.scripts.auto_fix`（序列化、repr 与 isinstance 语义由门面定义类保证），故组合类定义留门面、混入类在子模块定义；
4. **类型检查互调**：核心与策略混入互相调用对方方法（核心 `execute_plan` → 策略方法；策略 `_execute_interactive` → 核心 `_execute_auto` / `_generate_diff`）。若在任一混入中以运行时 `raise NotImplementedError` 桩声明对方接口，桩方法会在 MRO（方法解析顺序）中遮蔽对方实现，且无法通过调整基类顺序同时满足两个方向（实测：核心优先时策略桩被遮蔽、策略优先时核心桩被遮蔽，两轮各红 3/13 项）。结论：互调接口声明必须用 `TYPE_CHECKING` 块，仅服务类型检查、不产生运行时属性；
5. **守卫库存**：ADR-100 已将 `test_redos_structural_coverage.GUARDED_MODULES` 迁移至 `_auto_fix_regex.py: 2`，二级拆分不触碰守卫调用点，库存不变。

## 决策

1. **编排器按职责拆两混入**：`_OrchestratorCoreMixin`（`_auto_fix_orchestrator_core.py`，314 行）承载 `__init__` 状态、`register_provider`、`create_plan`、`execute_plan` 四路分发（含干跑路径）、`_find_provider_for_action`、`_execute_auto`（含批处理分组）、`_process_single_file`、`_apply_line_replacements`、`_apply_via_provider`、`_group_actions_by_provider`、`_resolve_file_path`、`_generate_diff` / `_generate_diff_from_content`、`_run_regression_tests`；`_OrchestratorStrategiesMixin`（`_auto_fix_orchestrator_strategies.py`，81 行）承载 `_execute_interactive` 与 `_execute_batch_pr`。两混入均属逐字搬移，拆分过程仅允许的修正为 lint/类型驱动的最小变更（接口声明块、导入补齐、解析助手），不改行为语义；
2. **组合类留门面**：`class AutoFixOrchestrator(_OrchestratorCoreMixin, _OrchestratorStrategiesMixin)` 定义于门面，`__module__` 不变；门面保留 `__all__` 14 符号、`create_default_orchestrator` / `run_auto_fix` 工厂、`guard_pattern` 模块级 `__getattr__`/`__dir__` 转发（ADR-100 不变）。导入方（`hooks_runner` 转发、`supply_runner` 延迟导入、五份测试）零改动；
3. **互调接口以 `TYPE_CHECKING` 声明**：核心混入声明 `_execute_interactive` / `_execute_batch_pr`，策略混入声明 `safety_level: FixSafetyLevel` 属性与 `_execute_auto` / `_generate_diff`，全部置于 `if TYPE_CHECKING:` 块——运行时不生成属性，MRO 无遮蔽，类型检查可解析 `self` 互调。拒绝 `raise NotImplementedError` 运行时桩（实测双向遮蔽）与 `Any` 逃逸（无必要且放宽检查面）；
4. **回归测试经门面解析 subprocess**：核心模块新增 `_resolve_subprocess()`，调用时 `getattr(门面, "subprocess")` 解析——门面属性被测试替换则跟随替换，未替换时门面属性即真实模块。门面以 `subprocess: Any = subprocess`（附 F811 说明注释）同名显式导出，理由：使类型检查对门面属性可见，同时保住 `patch("tools.scripts.auto_fix.subprocess.run")` 补丁路径。`logging` / `subprocess` 的门面导入附 F401 说明注释（patch 面与 logger 保留，非未用导入）；
5. **删基线条目收棘轮**：门面 127 行、两混入模块 314/81 行均低于行数上限，删除 `.jcode/baseline.json` 中 `tools/scripts/auto_fix.py` 的「文件超过 N 行」条目（ADR-100 决策 6 预告的收棘轮动作）。新子模块是否需登记基线已实测：两文件均未触发任何规则（结构/类型），免登记。

## 后果

- ✅ `auto_fix.py` 451 → 127 行，编排器真源分置核心/策略两文件（314/81 行），全组低于行数上限；基线条目删除，治理审计不再为该文件产出误报噪音；
- ✅ 行为与导入面零变更：定向测试 130 项全过（编排器/正则契约/守卫/分发/结构覆盖/`supply_runner` 集成/adg CLI 端到端）；`__all__` 14 符号全可达；`AutoFixOrchestrator.__module__` 仍为 `tools.scripts.auto_fix`；`python tools/scripts/auto_fix.py` 直跑冒烟 rc=0；
- ✅ patch 面经实测保全：`_resolve_subprocess()` 解析结果与门面 `subprocess` 同一性为真（`resolved is facade: True`），五处 `patch("tools.scripts.auto_fix.subprocess.run")` 语义不变；
- ⚠️ `TYPE_CHECKING` 接口声明是本仓混入拆分的首例：后续同类拆分（`supply_runner` 等）遇互调应沿用此形态而非运行时桩；声明块内签名须与实现漂移时同步维护（类型检查能捕捉实现侧签名漂移，声明侧漂移则静默）；
- ⚠️ 门面含两处 F401 与一处 F811 抑制注释，均为 ADR-101 patch 面决策的显式登记，第五门禁人审须以本 ADR 合看，不得以「删未用导入」方式清理。

## 相关决策

- ADR-100：`auto_fix` 一级拆分（本 ADR 为其第（2）步二级拆分，决策 6 预告的基线收棘轮）
- ADR-089：巨型文件拆分模式（真源子模块 + 门面保留语义 + 删基线条目）
- ADR-088：行数阈值棘轮（单源于 `rules_engine.max_lines_per_file`）
- ADR-096：`_common.py` 拆分先例（门面 patch 面保留）
- ADR-099：`exception_manager` 拆分（同批 P2#2 路径）

## 验证

- 定向测试：`tests/test_auto_fix_orchestrator.py` + `test_auto_fix_regex_contract.py` + `test_redos_guard_autofix.py` + `test_p1_2_auto_fix_dispatch.py` + `test_redos_structural_coverage.py` + `test_supply_runner_full.py` + `test_adg_cli_v2_e2e.py` 共 130 passed；
- `ruff check` + `ruff format --check`（门面与两混入模块）：All checks passed；
- `mypy`（三文件）：Success，no issues found；
- 直跑冒烟：`python tools/scripts/auto_fix.py` rc=0；冒烟断言 `__all__` 14 符号全可达、`_resolve_subprocess() is af.subprocess` 为真、`AutoFixOrchestrator.__module__ == "tools.scripts.auto_fix"`；
- 过程证据：运行时桩双向遮蔽实测两轮（核心桩遮蔽致 3 红、策略桩遮蔽致 13 红），改 `TYPE_CHECKING` 声明后 130 全过——互调接口形态由失败证据选定而非设计推测；
- 远程 CI：以推送后新 run 结果为准。
