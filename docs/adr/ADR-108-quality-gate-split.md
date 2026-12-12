# ADR-108: quality_gate 巨型拆分（按类分域子模块、门面 __all__ 保全、Engine 贴限与 patch 面复核留痕）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/quality_gate.py`（662 行）拆为门面 75 行 + 六子模块（`_quality_gate_models.py`/`_quality_gate_baseline.py`/`_quality_gate_exceptions.py`/`_quality_gate_engine.py`/`_quality_gate_engine_core.py`/`_quality_gate_engine_gates.py`，gates 最大 230 行）：报告模型、基线管理、例外管理按类分域，`QualityGateEngine` 再切核心/检查双混入（决策 3），`run_quality_gate` 留门面；`tools/scripts/adg_bootstrap.py` 分发清单补齐两门面子模块（决策 7）

## 背景

`quality_gate.py` 662 行。本 ADR 起草时 AST 复核：顶层 8 项——`GateResult`（50-58 行 dataclass）、`QualityGateReport`（62-126 行，`to_dict`/`to_sarif` 2 法）、`BaselineError`（129-130 行）、`BaselineManager`（133-242 行，8 法：`__init__`/`_current_index`/`_to_counts`/`load_baseline`/`save_baseline`/`get_baseline`/`update_baseline`/`compare_with_baseline`）、`ExceptionManager`（245-364 行，7 法：`__init__`/`add_exception`/`remove_exception`/`get_active_exceptions`/`_is_expired`/`is_excepted`/`apply_exceptions`）、`QualityGateEngine`（367-642 行，276 行类体含类头，12 法）、`run_quality_gate`（645-662 行）与模块级 `logger`（46 行）。模块头含 `_bootstrap` 双路引导（try `tools.scripts._bootstrap`、except 直跑导入，约 28-33 行，脚本直跑依赖）与 `config`/`hooks.baseline._issue_key`/`rules_engine.models` 导入块。`QualityGateEngine` 类体 276 行已贴 300 行阈值下限余量（含文件头将超限），是本次拆分峰值风险点。

拆分面核查（本 ADR 起草时 grep/AST 复核）：

- 测试直引门面：`tests/test_quality_gate_full.py:26-30` 自门面导入 `BaselineManager`/`ExceptionManager`/`QualityGateEngine` 等并逐类覆盖（`TestBaselineManager`/`TestExceptionManager`/`TestQualityGateEngineEvaluate`）；`tests/test_baseline_schema_isolation.py:21` 导入 `BaselineError`/`BaselineManager`；`tests/test_quality_gate_ratchet.py:30` 经 `domain_checks.run_quality_gate` 间接覆盖门面入口；`tests/test_hooks_runner*.py` 经 `hooks_runner.run_quality_gate` 覆盖（`test_hooks_runner.py:306`、`test_hooks_runner_handlers.py:145` patch 的是 `hooks_runner` 侧转发名，非本门面）；
- 源码消费方：本轮 grep 未见 `tools/scripts` 内对门面类的直引导入（`hooks_runner.py:572`、`hooks/domain_checks.py:17` 取的是 `ai_quality_gate.check_file`，非本模块同名类）；`run_quality_gate` 的源码侧转发在 `hooks` 域。门面零改动消费该结论仍须落盘全仓复核（见决策 5）；
- 本轮 grep 未见针对 `tools.scripts.quality_gate.*` 的模块级 `patch`/`setattr`（仅 `test_quality_gate_full.py:255、263` 对引擎实例方法 `_read_coverage_percent` 做 `monkeypatch.setattr`，作用于实例而非模块面）。本 ADR 不预断此结论覆盖落盘形态，处置分支见决策 5；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行、代码评审目标 ≤285 行（含头文件余量）。`QualityGateEngine` 整类入一子模块必超（类体 276 行 + 头文件与导入逾 300），按类分域对该类不成立，须预设再切预案（决策 3）。

## 决策

1. **按类分域逐字搬移**：报告模型（`GateResult`/`QualityGateReport`）、基线管理（`BaselineError`/`BaselineManager`）、例外管理（`ExceptionManager`）按原类界逐字迁入同目录子模块，方法体、docstring、dataclass 字段零改动，仅头文件按实测全局引用补齐导入；`run_quality_gate` 与 `logger`、`_bootstrap` 块留门面（`logger` 真源在门面、名 `tools.scripts.quality_gate` 不变；基线子模块以同名 `getLogger` 取同一对象——冒烟 `baseline 子模块.logger is 门面.logger` 通过）；
2. **门面 `__all__` 保全**：`quality_gate.py` 重写为门面，自子模块显式再导出六类一函数并以 `__all__` 声明（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态），`from tools.scripts.quality_gate import ...` 导入面逐字不变，脚本直跑与 `-m` 双路引导保留在门面（同 ADR-105 决策 3）；
3. **`QualityGateEngine` 贴限提示与再切预案**：引擎类体 276 行，整类入子模块将超 300 行阈值。落盘裁决走分支二（整类入子模块必超 300）：`QualityGateEngine` 于 `_quality_gate_engine.py` 组合 `_EngineCoreMixin`（`__init__`/`evaluate`/`update_baseline_on_success`，`_quality_gate_engine_core.py`）与 `_EngineGatesMixin`（9 法：各 `_gate_*`/`_read_coverage_percent`/`_count_issue_severities`，`_quality_gate_engine_gates.py` 230 行），组合类名仍 `QualityGateEngine`、MRO 为（core, gates）、12 方法相对顺序不变；`evaluate` 跨混入调用以 `TYPE_CHECKING` 声明块补全（运行期无属性、不遮蔽，沿 ADR-101 形态）。不得以新增基线条目放行超限文件；
4. **`__module__` 变化核查项**：类迁子模块后 `__module__` 变为子模块全名（与 ADR-107 决策 2 不同：本模块消费方以门面导入取类，类对象同一性不变，但 pickle、反射与异常栈中的类路径文本将变）。整合冒烟已核查：门面与子模块六类 `is` 全同一；`BaselineError` pickle 自洽往返，旧 pickle 经门面再导出解析（仓库无跨版本字节样本）；`to_dict`/`to_sarif` 无类全名字符串；全仓无 `__module__` 字符串/pickle 路径引用；
5. **patch 面落盘复核项（未决，处置分支预设）**：本 ADR 起草时 grep 未见模块级 patch（见背景），但落盘时主会话须以测试文件实测全集复核 `patch("tools.scripts.quality_gate.*")` / `setattr(...quality_gate...)` / `patch.object(quality_gate_module, ...)`。落盘复核结论走分支甲：确无 `patch("tools.scripts.quality_gate.*")`/`setattr(...quality_gate...)` 模块级 patch 面（仅两测试文件直引门面、实例方法级 monkeypatch），子模块直引、门面仅再导出（同 ADR-105 决策 2 口径），不引入解析层；脚本直跑与 `-m` 双路冒烟 exit 0（模块无 `__main__` 守卫，与原一致）；
6. **基线不新增与迁移脚本**：新代码不进存量（沿 ADR-102 决策 2 口径），落盘后以 `baseline recompute` 复验：本波三拆统一复算一致（54 存量/43 文件，门面三文件结构条目删除、零新存量）；一次性迁移脚本执行后删除（`.qg_migrate.py` 与 `.new` 片段已删），逐字搬移等价性由类/方法集合核对（原 5 类 27 法 + `run_quality_gate`/`logger` = 子模块集合，Engine 12 法 missing=[]）与定向测试证明（沿 ADR-103 决策 5）。

7. **分发面补齐（同批 adg_bootstrap 修正）**：`tools/scripts/adg_bootstrap.py` 的门面分发清单此前仅拷门面文件（`quality_gate.py`/`auto_fix.py`），而两门面在目标环境经绝对导入 `tools.scripts._*` 子模块加载，仅拷门面形成断链（ADR-100/101 的 auto_fix 分发同病，本批一并补）。处置：清单提为模块级常量 `_FACADE_SUBMODULES`（13 名：auto_fix 七子模块 + quality_gate 六子模块），`copy_jcode_scripts` 与 `copy_tools_scripts` 共用（防函数超长存量，常量含 ADR 溯源注释）；`_dep_` 前缀副本仅作备份件、不被导入，保留原形态。定向测试 `test_adg_bootstrap.py` + `test_adg_bootstrap_unit.py` 35 passed，静态三检与 `baseline recompute` 无新增存量。

## 后果

- ✅ 662 行单文件收敛为门面 75 行 + 六子模块（最大 gates 230 行），全部 ≤300 行生效阈值；`run_quality_gate` 与 `logger` 真源留门面、名不变；
- ⚠️ `QualityGateEngine` 贴限（决策 3）：整类方案必然超限，再切混入后出现「引擎子模块基类 + 门面组合类」双对象风险（同 ADR-104 后果条），直引引擎子模块者将缺 `_gate_*` 方法，整合须枚举直引为零；
- ⚠️ `__module__` 与 `logger` 名变更（决策 1、4）未在本 ADR 消除，靠整合冒烟核查；`_bootstrap` 双路引导若漏留门面，脚本直跑路径断裂（同 ADR-105 后果条）；
- ⚠️ patch 面结论（决策 5）为落盘复核快照，测试侧后续新增模块级绑定不在本 ADR 覆盖内，新增时须按分支乙补门面解析并回填；
- ⚠️ 分发断链形态（决策 7）仅在本批 `_FACADE_SUBMODULES` 清单内闭合，后续门面再拆子模块须同步更新该清单，否则目标环境导入断链。

## 相关决策

- ADR-105：ai_quality_gate 拆分（门面入口与双路引导保留、patch 面实测枚举口径）
- ADR-104：_ast_walkers 拆分（超限类再切组合形态、`TYPE_CHECKING` 声明块先例）
- ADR-103：supply_runner 拆分（门面 `__all__` 形态、门面解析处置分支先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）
- ADR-091：门禁阈值单源（本模块为门禁策略引擎入口）

## 验证

- 定向测试：`test_quality_gate_full.py`/`test_baseline_schema_isolation.py`/`test_quality_gate_ratchet.py`/`test_hooks_runner.py`/`test_hooks_runner_round2.py`/`test_hooks_runner_handlers.py`/`test_hooks_runner_contracts.py` 共 130 passed（分析工报告，主会话静态复验）；
- 集合核对与冒烟：原 5 类 27 法 + `run_quality_gate`/`logger` = 子模块集合（Engine 12 法 missing=[]）；门面与子模块六类 `is` 全同一；`run_quality_gate.__module__` 不变；基线子模块 `logger is` 门面 `logger`；脚本直跑与 `-m` 双路 exit 0；
- patch 面复核（决策 5）：分支甲定稿，无模块级 patch 面、不引入解析层（见决策 5）；
- 分发面（决策 7）：`test_adg_bootstrap.py` + `test_adg_bootstrap_unit.py` 35 passed；
- `ruff check` + `ruff format --check` 与 `mypy`（门面 + 六子模块 7 文件主会话复验干净）、`ai_quality_gate.check_file` 五检查（7 文件 `passed=True`、0 issues）、`baseline recompute` 一致（54 存量/43 文件），单文件行数全部 ≤300；
- 远程 CI：以推送后新 run 结果为准。
