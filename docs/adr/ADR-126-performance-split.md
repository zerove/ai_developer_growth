# ADR-126: performance 拆分（四类按模型/缓存/优化器切分、FileCache 类属性替换面待核、perf_benchmark 仅注释提及）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/performance.py`（原 484 行，四类：`CacheEntry`/`PerformanceMetrics`/`FileCache`/`PerformanceOptimizer`）拆为门面与域子模块；门面保留四类对外形态，类按模型、文件缓存与规则优化器三域迁入子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 484 行版本为准）：四类——`CacheEntry`（35 行，dataclass 四字段）、`PerformanceMetrics`（45 行，dataclass）；`FileCache`（60 行，8 方法：`__init__`、`_load_disk_cache`、`get`、`set`、`save`、`clear`、`stats`、`_check_file_worker`，其中 `_check_file_worker` 为静态工作函数并在 381/406 行由并行与串行路径调用）；`PerformanceOptimizer`（206 行，13 方法：`__init__`、`metrics`、`diagnostics`、`optimized_check_directory`、`_partition_files`、`_run_checks_parallel_or_serial`、`_build_metrics`、`_parallel_check`、`_serial_check`、`_collect_files`、`_detect_language`、`_get_memory_usage`、`format_metrics`）。模块 docstring（7 行）声明本模块当前无生产调用方：仅 `perf_benchmark.py` 与测试引用，生产增量缓存由 `checker.check_directory` 提供。

消费面核查（落盘前实测）：

- 三测试文件直引门面：`tests/test_performance_extended.py:8-9` 以模块绑定加批量导入（含 `FileCache`），`tests/test_performance_edge.py:8` 导入 `PerformanceOptimizer`，`tests/test_performance_worker_none_observable.py:29` 导入 `FileCache` 与 `PerformanceOptimizer`；拆分后三文件导入面必须逐字不变；
- 类属性替换面待核（本文件特有风险）：`test_performance_extended.py:251/268/291` 以 `monkeypatch.setattr(FileCache, "_check_file_worker", staticmethod(...))` 替换类属性，`test_performance_worker_none_observable.py:71-76/94-105` 以直接类属性赋值替换并还原（ADR-076 三态可观测语义）。替换后并行提交（381 行）与串行调用（406 行）必须真实命中替身，静态工作函数归属以整合复核为准，未核前不得宣称保全（登记未决项 U126-1）；
- `perf_benchmark` 仅注释提及：`tools/scripts/perf_benchmark.py:85` 注释记载其取代原对 `PerformanceOptimizer` 的基准，docstring 7 行同指该工具，无代码导入本模块，拆分不涉及其文件（登记未决项 U126-2 顺带复核注释口径不误伤）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除，新代码不进存量（逐条对应待整合实测回填）。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **门面留四类对外形态**：`performance.py` 重写为门面，保留原 docstring（含无生产调用方声明）要旨，自子模块显式再导出 `CacheEntry`/`PerformanceMetrics`/`FileCache`/`PerformanceOptimizer` 并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。四类字段与方法签名逐字不变，三测试文件导入零改动；
2. **按域逐字迁入子模块**：模型域（`CacheEntry`/`PerformanceMetrics`）、缓存域（`FileCache` 八方法）、优化器域（`PerformanceOptimizer` 十三方法）按域逐字迁入子模块，方法体零改动，仅每子模块头文件按实测全局引用补齐导入（`_common` 两符号导入须单源定点）；
3. **`_check_file_worker` 类属性替换面保全（待核登记）**：全仓枚举确认两测试文件共五处类属性替换后，`FileCache` 必须仍是一个可被类属性赋值替换、且替换后经 `_parallel_check` 提交与 `_serial_check` 调用真实生效的类对象；工作函数若迁子模块，调用点须经类/门面当前属性解析（沿 ADR-103/110 通则与 ADR-120 决策 2 先例），不得以子模块裸名直调绕过替换。该面须以 `test_performance_extended.py` 与 `test_performance_worker_none_observable.py` 复验，未复验前不得宣称保全（登记未决项 U126-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原四类及 `FileCache` 8 方法、`PerformanceOptimizer` 13 方法等于门面与子模块集合）与定向测试证明。

## 后果

- ✅ 484 行单文件收敛为门面加三域子模块，三测试文件导入面逐字不变；
- ⚠️ `_check_file_worker` 类属性替换为静默失效高风险：调用点若直引子模块全局，错误注入替身将不生效而 none 可观测用例可能假绿，须定向复验（决策 3）；
- ⚠️ `perf_benchmark` 仅注释提及，易误判为代码消费面而越界改其文件，须明确其零触碰（决策与 U126-2）；
- ⚠️ 本模块 docstring 明示无生产调用方，拆分不得借机宣称其为生产加速组件。

## 相关决策

- ADR-120：ast_fixer 拆分（类属性替换面保全先例）
- ADR-076：并行 worker 返回 None 的可观测性（替换面语义真源）
- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面解析通则先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）

## 验证

- 整合实测（行数）：原 484 行 → 门面 `performance.py` 79 行 + `_performance_models` 36 行 + `_performance_cache` 165 行 + `_performance_optimizer` 181 行 + `_performance_execution` 152 行 + `_performance_resolver` 28 行，全部在 300 行上限内，四类集合与方法集合等价（FileCache 8 法、PerformanceOptimizer 13 法）；
- 计划命令复跑：`ruff check` 与 `ruff format --check`（新六文件集）全绿，`mypy performance.py` 成功无问题，定向测试 `test_performance_edge` 与 `test_performance_extended` 与 `test_performance_worker_none_observable` 合计 23 passed；
- 替身面结论：`ProcessPoolExecutor`/`as_completed` 两处门面模块属性经 `_performance_resolver._resolve_attr` 按门面当前属性到达执行域（活体冒烟命中标记成立），`FileCache._check_file_worker` 类属性经门面类对象实时读取到达并行与串行两路（活体冒烟：替换为返回 None 后两文件均记入失败表），门面导出 `FileCache` 与子模块类同一对象（`is` 为真），`__init__` 内 `FileCache()` 构造经门面解析；
- 结构检查：`check_structure_patterns` 对门面与五子模块零命中，本文件结构存量 1 条随拆分删除，`perf_benchmark.py` 零触碰（`git diff` 为空）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U126-1 类属性替换面经类与门面双解析复验闭合；U126-2 `perf_benchmark` 仅注释口径已核且零触碰；U126-3 `_common` 两符号单源保全；U126-4 行数与基线对应关系以本节回填闭合。前任车道两次失败未落盘，本节结论以重派车道落盘实测为准。
