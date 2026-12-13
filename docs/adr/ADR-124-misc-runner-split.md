# ADR-124: misc_runner 拆分（24 函数无类按 exception/dep-graph 两簇加独立 handler 切分、forwarded 映射键保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/hooks/misc_runner.py`（原 494 行，24 函数无类）拆为门面与域子模块；门面保留全部 24 函数再导出形态，函数按 exception 簇、dep-graph 簇与独立 handler 组迁入子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 494 行版本为准）：24 个顶层函数、无类——exception 簇 `_make_exception_manager`（34 行）、`_exception_request`（42 行）、`_exception_review`（68 行）、`_exception_list`（93 行）、`_to_rfc3339`（120 行）、`_write_exception_list_json`（145 行）、`_exception_check_expirations`（168 行）、`_exception_sync_gitops`（181 行）、`_handle_exception`（196 行分发）、`_emit_or_write`（222 行）；dep-graph 簇 `_dep_graph_build`（231 行）、`_load_sbom_file`（251 行）、`_dep_graph_analyze`（270 行）、`_dep_graph_circular`（287 行）、`_dep_graph_conflicts`（307 行）、`_dep_graph_impact`（327 行）、`_dep_graph_export`（363 行）、`_handle_dep_graph`（371 行分发）；独立 handler 组 `_handle_install_hooks`（399 行）、`_handle_learn`（413 行）、`_handle_db_maintain`（432 行）、`_close_store_quietly`（455 行）、`_handle_dashboard`（463 行）、`_handle_docs_validate`（477 行，至文件尾）。头部自 `dependency_graph`（18 行）与 `exception_manager`（24 行）导入上游门面符号，并含 `supply_chain`（29 行）导入。

消费面核查（落盘前实测）：

- `_hooks_runner_forwarded` 懒映射一条：`tools/scripts/_hooks_runner_forwarded.py:35-56` 以模块名 `tools.scripts.hooks.misc_runner` 为键登记 20 个符号（`_close_store_quietly` 等至 `_make_exception_manager`），由 `hooks_runner` 门面 PEP 562 `__getattr__` 按需解析转发；拆分后该映射指向的模块仍须是本门面且 20 键逐字可达；
- 两测试模块绑定导入：`tests/test_misc_runner_full.py:19` 与 `tests/test_misc_runner_round2.py:25` 均以 `from tools.scripts.hooks import misc_runner as mr` 绑定门面模块后经属性访问与替身边界调用，模块绑定形态必须逐字保全；
- 合同测试直引：`tests/test_exception_policy_input_contract.py:26` 自门面直引 `_to_rfc3339` 锁定 RFC3339 归一化（该符号不在 forwarded 20 键内，须经门面再导出保全）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除，新代码不进存量（逐条对应待整合实测回填）。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **三组逐字切分**：exception 簇、dep-graph 簇与独立 handler 组（含其辅助 `_close_store_quietly`/`_emit_or_write`）按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；`misc_runner.py` 重写为门面，自子模块显式再导出 24 函数并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）；
2. **forwarded 映射键保全与命名禁令（本文件硬约束）**：新子模块命名严禁与 `_hooks_runner_forwarded` 中本模块 20 个映射键冲突——子模块文件名与门面再导出符号名均不得与任一映射键同名到遮蔽或混淆 PEP 562 转发解析；门面须保证 20 键经 `tools.scripts.hooks.misc_runner` 属性路径仍可达且同一对象，`hooks_runner` 门面与 forwarded 文件零改动；
3. **两测试与合同测试面保全**：`misc_runner as mr` 模块绑定、`_to_rfc3339` 门面直引两条路径拆分后逐字不变；簇内跨组调用（如 `_handle_exception` 调 `_make_exception_manager`、`_write_exception_list_json` 调 `_to_rfc3339`）落点以不破坏替身边界为先，整合时定逐条对应（登记未决项 U124-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 24 函数等于门面与子模块集合、forwarded 20 键全在场）与定向测试证明。

## 后果

- ✅ 494 行单文件收敛为门面加域子模块，forwarded 懒映射、两测试模块绑定与合同直引三条路径逐字不变；
- ⚠️ 子模块命名与映射键冲突为静默风险：同名即可能令转发解析指向子模块对象而非门面函数，须以键集合核对拦截（决策 2）；
- ⚠️ `_to_rfc3339` 不在 forwarded 键内，易在再导出时漏带，须以合同测试复验（决策 3）；
- ⚠️ `_handle_dashboard` 函数内延迟导入 dashboard 符号的既有形态不得在迁移中改写为顶层导入。

## 相关决策

- ADR-110：hooks_runner 拆分（门面转发与解析先例，本文件为其 misc 域上游）
- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-099：exception_manager 拆分（本文件 exception 簇的上游门面）
- ADR-112：dependency_graph 拆分（本文件 dep-graph 簇的上游门面）

## 验证

- 整合实测（行数）：原 494 行 → 门面 `misc_runner.py` 110 行 + `_misc_runner_exception` 209 行 + `_misc_runner_dep_graph` 200 行 + `_misc_runner_handlers` 120 行 + `_misc_runner_resolver` 31 行，全部在 300 行上限内，24 函数集合等价（9+9+6）；
- 计划命令复跑：`ruff check` 与 `ruff format --check`（新五文件集）全绿，`mypy misc_runner.py` 成功无问题，定向测试 `test_misc_runner_full` 与 `test_misc_runner_round2` 与 `test_exception_policy_input_contract` 合计 54 passed, 1 skipped；
- 替身面结论：`patch.object(mr, ...)` 分发五点、构造符号 `SupplyChainScanner`/`analyze_dependency_graph` 共 14 处调用点经 `_misc_runner_resolver._resolve_attr` 按门面当前属性到达，活体冒烟确认 `_to_rfc3339` 输出正确，`from tools.scripts.hooks.misc_runner import _to_rfc3339` 逐字可用，forwarded 19 键在门面均可达且未改动，子模块名与该映射键无冲突；
- 结构检查：`check_structure_patterns` 对门面与四子模块实测零命中，本文件结构存量 1 条随拆分删除（波五基线刷新 41/31 → 46/32，组成见 ADR-124 提交与基线提交验证节）；解析器 `Any` 经检查器实测零计数，零新增存量；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U124-1 分发与构造符号十四处解析落点以本节为准；U124-2 forwarded 同一性与子模块命名避让以本节为准；U124-3 `_handle_dashboard` 延迟导入形态逐字保全（handlers 域审计排除说明在案）；U124-4 行数与基线对应关系以本节回填闭合。同簇直调点若后续新增门面替身，须按 ADR-103 追加解析（本车道仅起草，整合复验由协调者执行）。
