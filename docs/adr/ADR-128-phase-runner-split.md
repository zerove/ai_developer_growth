# ADR-128: phase_runner 拆分（别名解析与阶段表按域切分、无字符串 patch 面、钩子门面消费面保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/hooks/phase_runner.py`（原 470 行，附带 `Any` 1 处与函数级存量 1 条）拆为门面与域子模块；门面保留钩子阶段入口与结果类对外形态。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 470 行版本为准）：阶段别名解析簇（`_resolve_alias`、`_resolve_phase_func`，经门面属性解析各阶段实现）、阶段编排簇（`_run_phase`、`_resolve_order`、`_load_phase_tables`、`_run_parallel_checks`、`_print_results_in_order`、`_run_sequential_phases`、`_run_full`）、单阶段实现簇（lint/format/typecheck/test/security/quality-gate/governance-audit 七个阶段函数）、独立能力簇（`_run_semantic_check`、`_run_ast_fix`、`FileFixResult`、`_fix_single_file`、`_print_directory_summary`、`_run_hallucination_scan`）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：全仓无对 `phase_runner` 的字符串 patch 面，即无测试以 `patch("...phase_runner...")` 或 `patch.object` 替换门面名；`_run_semantic_check` 仅被真实钩子路径消费（见语义降级可见性测试对其真实路径的引用）。拆分后替身面风险低，但阶段函数经 `_resolve_alias`/`_resolve_phase_func` 的既有门面解析形态必须原样保留，不得改为子模块直引；
- 附带存量：`Any` 1 处（`_fix_single_file` 的 `fixer: Any` 参数）与函数级存量 1 条随拆分处理，新代码不进存量，逐条对应待整合实测回填；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。前五波 ADR-110~127 已收敛 20 文件、基线降至 46/32，本波为第二批清零的四文件之一。

## 决策

1. **门面留钩子阶段对外形态**：`phase_runner.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出阶段入口、编排入口与 `FileFixResult`（及经整合实测确认的再导出符号）并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **别名解析形态保全（本文件硬约束）**：`_resolve_alias`/`_resolve_phase_func` 继续经门面当前属性解析各阶段实现，被替换名一律经门面解析，不得直引子模块全局（沿 ADR-103/110 门面解析通则，及 ADR-100 按门面属性读先例）；
3. **按域逐字迁入子模块**：阶段实现域、阶段编排域（阶段表加载、顺序解析、平行/串行执行、结果打印）、独立能力域（语义检查、AST 修复、幻觉扫描）按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U128-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；附带 `Any` 1 处与函数级存量 1 条的最终处置以整合实测为准（登记未决项 U128-2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对与定向测试证明。

## 后果

- ✅ 470 行单文件收敛为门面加域子模块，钩子阶段消费面零改动；
- ⚠️ 无字符串 patch 面降低替身面风险，但 `_resolve_alias` 门面解析若改直引将使阶段替换静默失效，须单源定点（决策 2）；
- ⚠️ 阶段表加载与顺序解析涉及配置真源，误复制将生双真源漂移，须全文件复验；
- ⚠️ `_fix_single_file` 的 `Any` 参数为附带存量，拆分时不得顺手扩散为新增存量。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-100：`_resolve_guard` 按门面属性解析先例
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `phase_runner.py` 142 行 + `_phase_runner_commands` 262 行 + `_phase_runner_phases` 217 行 + `_phase_runner_resolver` 27 行 + `_phase_runner_state` 30 行，全部在 300 行上限内；HEAD 22 个顶层符号门面零缺失，`FileFixResult.__module__` 为门面；
- 替身面结论：无字符串 patch 面，消费面 `_run_semantic_check` 可导入；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（16 文件）全绿、最大 272 行，联合定向 146 passed（`phase_runner_missing_path` + `regex_cache` + `redos_guard` + `auto_fix` ×3 + `basic_checks` ×2），另 `test_hooks_runner` 80 例含于三文件组 80 passed；
- 结构检查与基线对应关系：原门面 Any 1 条 + 结构文件 1 条 + 结构函数 1 条三条删除，存量迁移至 `_phase_runner_commands`（Any 1 为 `_fix_single_file` 的 `fixer: Any` 预存标注、函数级 1 为 `_run_ast_fix` 56 行预存超限，两者随迁移显形并登记）；全波基线 46/32 → 41/29，所有文件条目删除 4、仅 `_phase_runner_commands` 新登记 1 文件 2 条（预存迁移显形）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U128-1 各域子模块落点与最终行数以本节回填闭合；U128-2 附带 Any 1 处与函数级存量 1 条处置以本节回填闭合（随迁移显形并登记）；U128-3 无字符串 patch 面结论经整合实测复核确认；U128-4 行数与基线对应关系以本节回填闭合。U128~U131 全部关闭为非阻塞。
