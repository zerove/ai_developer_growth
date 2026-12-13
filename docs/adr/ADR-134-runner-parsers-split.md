# ADR-134: runner_parsers 拆分（13 个 parser 组装函数按域分居、转发惰性映射消费面保全、契约测试直引 _add_dep_graph_parsers）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/hooks/runner_parsers.py`（原 418 行）拆为门面与域子模块；门面保留 `_build_parser` 与全部 `_add_*` 组装函数对外形态，继续承接转发惰性映射的消费面。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 418 行版本为准）：函数面（`_build_parser`、`_add_doctor_baseline_parsers`、`_add_extended_scan_parsers`、`_add_core_gate_parsers`、`_add_analysis_parsers`、`_add_exception_dep_parsers`、`_add_exception_action_parsers`、`_add_dep_graph_parsers`、`_add_review_ledger_args`、`_add_supply_chain_subparsers`、`_add_security_parsers`、`_add_signature_sbom_parsers`、`_add_workflow_parsers`，共 13 个 parser 组装函数）。

消费面核查（落盘前实测）：

- 转发惰性映射结论（本文件关键事实）：`tools/scripts/_hooks_runner_forwarded.py` 以惰性转发映射登记 `tools.scripts.hooks.runner_parsers` 模块的 10 个符号（`_build_parser` 及 9 个 `_add_*_parsers`）；拆分后门面须继续提供该映射登记的全部符号且可被惰性解析到达，映射真源侧零改动（同 ADR-110 门面形态先例）；
- 契约测试直引结论（本文件另一关键事实）：`tests/test_ci_supply_chain_workflow_contract.py` 直引 `from tools.scripts.hooks.runner_parsers import _add_dep_graph_parsers` 并两次调用之组装子解析器做契约断言；拆分后该直引路径与函数签名、注册行为须逐字不变；
- 域划分（以拆分前函数面为准）：组装根域（`_build_parser`，内含基础命令循环与全部 `_add_*` 注册调用序）、基础与门禁域（`_add_doctor_baseline_parsers`/`_add_extended_scan_parsers`/`_add_core_gate_parsers`/`_add_analysis_parsers`）、例外与依赖图域（`_add_exception_dep_parsers`/`_add_exception_action_parsers`/`_add_dep_graph_parsers`）、安全与供应链域（`_add_review_ledger_args`/`_add_supply_chain_subparsers`/`_add_security_parsers`/`_add_signature_sbom_parsers`/`_add_workflow_parsers`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（本文件以惰性映射与直引为消费面，通则类推适用）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前六波 ADR-110~131 已收敛 24 文件，本波为第三批清零的四文件之一。

## 决策

1. **门面留 parser 组装对外形态**：`runner_parsers.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `_build_parser` 及全部 `_add_*` 组装函数，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。惰性转发映射登记的 10 个符号逐字可达，映射文件零改动；既有导入面与函数签名逐字不变；
2. **契约直引保全（本文件硬约束）**：`_add_dep_graph_parsers` 的门面直引路径、签名与子命令注册行为逐字不变；`_build_parser` 内 `_add_*` 注册调用序逐字保全，禁止因分域改变子命令注册次序或参数面；
3. **按域逐字迁入子模块**：基础与门禁域、例外与依赖图域、安全与供应链域按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；组装根自然留门面或归入基础域以整合实测为准，各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U134-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（含惰性映射 10 符号可达性）与定向测试证明（登记未决项 U134-2）。

## 后果

- ✅ 418 行单文件收敛为门面加域子模块，hooks_runner 转发面与契约测试直引零改动；
- ⚠️ 惰性映射登记符号若有一未经门面可达将致 hooks_runner 对应子命令静默丢失，须以可达性复验（决策 1）；
- ⚠️ `_build_parser` 注册序漂移将改变帮助文本与默认子命令解析行为，须逐字保全（决策 2）；
- ⚠️ 组装函数误复制副本将致门面与子模块双真源、参数面漂移，须单源定点。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 与转发惰性映射先例）
- ADR-128：phase_runner 拆分（转发面保全先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `runner_parsers.py` 418→114 行 + `_runner_parsers_basic` 152 + `_runner_parsers_exception_dep` 114 + `_runner_parsers_security` 139，全部在 300 行上限内；13 符号 AST 逐函数等价（mismatch=[]），12 个 `_add_*` 与子模块 `is` 同一对象；
- 消费面结论：`_build_parser()` 构建成功且 `lint`/`dep-graph analyze`/`supply-chain scan` 解析通过；契约测试直引 `_add_dep_graph_parsers` 自门面导入同一对象；惰性映射键 `tools.scripts.hooks.runner_parsers` 未被新子模块名占用；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（22 文件）全绿、最大 172 行；定向契约 + hooks_runner 五件 156 passed；
- 结构检查与基线对应关系：基线结构文件条目 1 条删除，无新增；全波基线 41/29 → 37/25，四文件条目全删、零新增；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U134-1 各域子模块落点与最终行数以本节回填闭合；U134-2 符号同一性经活体验确认；U134-3 契约直引面以本节回填闭合；U134-4 行数与基线对应关系以本节回填闭合。U132~U135 全部关闭为非阻塞。
