# ADR-116: chaos_experiment_runner 拆分（单类按实验域切混入、config/client/time 整模块替身经门面解析）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/chaos_experiment_runner.py`（524 行）拆为门面与域子模块。门面保留模块常量（`EXPERIMENT_PLURAL_MAP`、`EXPERIMENT_CONFIGS`）、类对象装配与 `main`，并保留 `config`/`client`/`time` 等整模块导入名供测试替身到达。子模块最终行数与逐方法归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`chaos_experiment_runner.py` 524 行，单类 `ChaosExperimentRunner`（109-481 行，18 方法）加模块级 `main`（484-520 行）。类外仅两组实验常量（`EXPERIMENT_PLURAL_MAP` 与 `EXPERIMENT_CONFIGS`，十种实验的资源名与默认参数）。类内分三簇：构造与分发簇（`__init__`、`_apply_experiment`、`run_experiment`、`run_scheduled_experiments`）、实验创建簇（`_create_*_experiment` 十方法）、生命周期簇（`_monitor_experiment`、`_cleanup_experiment`、`_parse_duration`）。模块头导入 `config` 与 `client`（自 `kubernetes` 包整模块导入）、`time`、`yaml`、`ApiException`（自 `kubernetes.client.rest`）。

patch 面核查（落盘前实测）：

- 整模块替身面集中于 `tests/test_chaos_runner.py`：`config.load_incluster_config`、`config.load_kube_config`、`client.CustomObjectsApi`、`client.CoreV1Api`、`client.AppsV1Api` 五处字符串 patch（40-44 行），作用于 `__init__` 的客户端初始化，构造路径含 `ConfigException` 回退分支。
- `time` 整模块替身两处（185、194 行，以假模块对象整体替换门面 `time` 名）与 `time.sleep` 属性替身一处（206 行）形态不同，前者只改门面命名空间的子模块绑定，子模块自绑 `time` 将静默失效。
- 类面替身一处：对 `ChaosExperimentRunner.__init__` 打桩（219 行）以构造免初始化实例。另有命令行冒烟经 `-m tools.scripts.chaos_experiment_runner --help` 覆盖 `main` 与参数解析（226 行）。
- 构造分发硬依赖：`__init__` 以按名查找 `getattr(self, f"_create_{name.lower()}_experiment")` 装配十种创建方法，混入类拆分后该按名查找必须仍在实例类上命中全部十方法（见决策 2）。

窗口前提：行数阈值口径以 ADR-102 纠偏为准，生效文件上限 300 行，逐文件目标 ≤300 行，原文件基线 1 条 `structure` 存量随拆分删除且禁新增存量（ADR-102 决策 2）。patch 面通则沿 ADR-103/110 门面解析先例。逐字搬移等价性以符号集合核对加定向测试证明，不以行数达标替代语义复核。

## 决策

1. **门面留常量、装配与入口**：`chaos_experiment_runner.py` 重写为门面，保留原 docstring（用法三例逐字不变）、两组实验常量、类对象装配、`main` 与 `config`/`client`/`time`/`yaml`/`ApiException` 导入名。门面对外符号集合（类、两常量、`main`）逐字不变，自门面导入的既有姿势不受影响。
2. **单类按域切混入**：`ChaosExperimentRunner` 按三簇切为混入类，门面以组合类装配保全类名与方法集合。实验创建簇十方法迁入同一子模块为宜，因 `EXPERIMENT_CONFIGS` 的键名与方法名按约定对应（注释明示 `_create_<lower>_experiment`），拆散至多文件将放大按名查找的漏迁风险。方法体逐字不变，仅子模块头文件按实测全局引用补齐导入。
3. **`config`/`client`/`time` 经门面解析**：子模块内对 `config`、`client`、`time` 的引用一律改走门面解析（沿 ADR-103 决策 2 与 ADR-110 通则，运行期读取门面当前属性），使整模块替身（假 `time` 模块整体替换）与属性替身（`config.load_*`、`client.*Api`、`time.sleep`）均在子模块调用点生效。不得在子模块以自绑导入名直引三者。`__init__` 落在门面组合类还是迁入子模块，两解均须保真源调用点经门面解析，最终落点以整合实测回填。
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）。一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原类、18 方法、两常量、`main`）与定向测试证明（沿 ADR-103 决策 5）。无 `kubernetes` 集群时以替身测试为唯一活路，冒烟仅限 `--help` 路径，不得触发真实客户端初始化。

## 后果

- ✅ 524 行单文件收敛为门面加域子模块，十种实验的按名分发表零改动，类名与导入面逐字保全。
- ⚠️ `time` 整模块替身是最易静默失效的一面：子模块若自绑 `time`，假模块替换将无声落空而测试可能仍绿打开假象（见决策 3），整合复验须以行为断言关闭该项，不得仅以测试全绿结案。
- ⚠️ 客户端初始化含 `ConfigException` 回退分支，两条配置路径均须经替身覆盖，拆分后回退语义未复验前不得宣称保全。
- ⚠️ `yaml` 与 `ApiException` 的实际引用点在本草稿中未逐点登记，子模块导入按落盘实测补齐，整合时须回填引用点结论。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（整模块替身面经门面解析通则）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-112：dependency_graph 拆分（按方法域切混入、组合类留门面先例）

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 96 行、`_chaos_constants.py` 83 行、`_chaos_definitions.py` 198 行（十个 `_create_*_experiment`）、`_chaos_kube.py` 128 行、`_chaos_execution.py` 102 行（`__init__`/`run_experiment`/`run_scheduled_experiments`）、`_chaos_resolver.py` 65 行，全部 ≤300 行。`test_chaos_runner.py` 32 passed；`ruff check`/`format --check`/`mypy` 六文件与五检查全绿；活体冒烟确认三 `Api` 替身经门面在无异常路径到达、`-m --help` 退出 0、`__module__` 保门面、`__all__` 无缺失。`yaml`/`ApiException` 引用点随落盘归属子模块（门面保留导入名供替身面），`__init__` 真源落 `_chaos_execution.py` 且 `config`/`client`/`time` 三名经门面解析（整模块 `time` 替身由解析器在调用点读取门面当前属性）。
- 基线：本文件 1 条 `structure` 存量已随拆分删除，子模块零新增存量；全波 `quality-gate --full` 431 通过 0 失败，`baseline recompute` 44 条/33 文件与现状一致（48/37→44/33）。
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：`yaml`/`ApiException` 归属见上（关）；`__init__` 真源落子模块且经门面解析（关）；子模块行数与归属已实测回填（关）；基线条目已删并复算一致（关）。四项全关，本 ADR 验证完成，终裁以远程 CI 为准。
