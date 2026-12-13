# ADR-132: store 拆分（CheckStore 类 16 方法按域分居、8 顶层函数保全、patch 面打门面 CheckStore）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/store.py`（原 440 行）拆为门面与域子模块；门面保留 `CheckStore` 类、8 个顶层函数与对外形态。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 440 行版本为准）：类面（`CheckStore` 类含 16 个方法：`__init__`、`close`、`record_run`、`get_latest_run`、`get_run_history`、`get_latest_file_results`、`get_cached_result`、`set_cached_result`、`commit`、`get_cached_files`、`cache_hit_rate`、`prune_history`、`prune_cache`、`add_snapshot`、`get_snapshots`、`clear_snapshots`）；8 个顶层函数（`init_db`、`get_connection`、`close_connection`、`_record_run`、`_insert_file_results`、`_insert_rule_violations`、`record_run` 及 `compute_rules_signature` 再导出面）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：patch 面 2 处打门面 `CheckStore`——`tests/test_misc_runner_full.py` 以字符串 patch 两次替换 `tools.scripts.rules_engine.store.CheckStore`（正常返回替身与抛错替身各一）；拆分后 `CheckStore` 必须继续经门面当前属性被消费方解析，消费方构造调用点不得改为子模块直引；
- 类方法域划分（以拆分前类体为准）：运行记录域（`record_run`/`get_latest_run`/`get_run_history`/`get_latest_file_results`）、增量缓存域（`get_cached_result`/`set_cached_result`/`commit`/`get_cached_files`/`cache_hit_rate`/`prune_cache`）、趋势历史域（`prune_history`/`add_snapshot`/`get_snapshots`/`clear_snapshots`）；顶层写盘辅助（`_record_run`/`_insert_file_results`/`_insert_rule_violations`/`record_run`）与运行记录域同源，拆分时须保持同一事务语义；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前六波 ADR-110~131 已收敛 24 文件，本波为第三批清零的四文件之一。

## 决策

1. **门面留存储层对外形态**：`store.py` 重写为门面（或类体分居后门面组装），保留原 docstring 要旨，自子模块显式再导出 `CheckStore` 及其 16 个方法面、8 个顶层函数与 `compute_rules_signature` 再导出面，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **patch 面保全（本文件硬约束）**：2 处打门面 `CheckStore` 的字符串 patch 在拆分后必须仍经门面当前属性解析到真实构造路径；门面 `CheckStore` 与子模块真源类须为同一类对象（或经门面绑定转发），禁止复制类体造成双类漂移（沿 ADR-131 同一对象保全先例）；
3. **按域逐字迁入子模块**：运行记录域、增量缓存域、趋势历史域及顶层连接与写盘辅助按域逐字迁入子模块，方法体与函数体零改动，仅每子模块头文件按实测全局引用补齐导入；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U132-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（含 `CheckStore` 类同一性）与定向测试证明。

## 后果

- ✅ 440 行单文件收敛为门面加域子模块，存储层消费面零改动；
- ⚠️ `CheckStore` 若门面与子模块各存一份类体将致 patch 静默失效、替身与真类不一致，须以同一性复验（决策 2）；
- ⚠️ 顶层 `_record_run`/`_insert_*` 与类方法跨域调用点落点错误将致事务边界漂移，须结构性调用点逐一清点；
- ⚠️ 连接管理（`get_connection`/`close_connection` 按路径缓存连接对）为跨域共用辅助，须单源定点，禁止复制。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-131：auto_fix 拆分（同一字典对象保全、再导出面零触碰先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `store.py` 440→45 行 + `_store_resolver` 26 + `_store_connection` 75 + `_store_records` 95 + `_store_runs` 81 + `_store_cache` 157 + `_store_trends` 74 + `_store_class` 36，全部在 300 行上限内；8 个 HEAD 顶层符号门面零缺失；
- 类同一性：`CheckStore.__module__` 为门面 `tools.scripts.rules_engine.store`，16 方法（含 `__init__`）经三混入完整可达；
- 替身面结论：字符串 `patch("tools.scripts.rules_engine.store.CheckStore")` 2 处活体可达；门面 `_record_run` 替换与 `_connections` 重绑后经解析器均可达；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（22 文件）全绿、最大 172 行；定向 131 passed（含原 2 处字符串 patch 文件）；
- 结构检查与基线对应关系：基线结构文件条目 1 条删除，无新增；全波基线 41/29 → 37/25，四文件条目全删、零新增，全波收敛于零新增；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U132-1 各域子模块落点与最终行数以本节回填闭合；U132-2 类同一性经活体验确认；U132-3 patch 面 2 处到达性经活体验确认；U132-4 行数与基线对应关系以本节回填闭合。U132~U135 全部关闭为非阻塞。
