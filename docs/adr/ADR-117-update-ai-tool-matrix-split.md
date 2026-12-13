# ADR-117: update_ai_tool_matrix 拆分（ToolMatrixUpdater 按域切混入、路径常量替身经门面解析、_tool_matrix_cli 既有依赖保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/update_ai_tool_matrix.py`（498 行）拆为门面与域子模块。门面保留模块常量（`logger`、`MATRIX_PATH`、`CONFIG_PATH`、`CACHE_PATH`）、`ModelInfo`、`main` 与既有 `_tool_matrix_cli` 四符号导入，并保留 `ToolMatrixUpdater` 类对象装配面。子模块最终行数与逐方法归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`update_ai_tool_matrix.py` 498 行，模块常量四项（`logger`、`MATRIX_PATH`、`CONFIG_PATH`、`CACHE_PATH`，55-59 行），`ModelInfo` dataclass（63-80 行），`ToolMatrixUpdater` 类（83-472 行，22 方法），异步 `main`（475-494 行）。类内分四簇：配置与缓存装载簇（`_load_config`、`_load_cache`、`_save_cache`、`load_matrix`）、矩阵解析簇（`_parse_matrix`、`_parse_models`、`_parse_tools`）、版本检查簇（`check_model_updates`、`_check_github_releases`、`_check_pypi`、`_check_cli_versions`）、报告生成与更新簇（`generate_report`、`_build_model_section`、`_build_tool_section`、`_build_cli_versions`、`_build_recommendations`、`update_matrix`、`_process_model_updates`、`_process_tool_updates`、`_apply_model_update`、`_apply_tool_update`）。模块头既有依赖两支：自 `_tool_matrix_cli` 导入 `_handle_report`、`_handle_update`、`_parse_args`、`_run_checks` 四符号，自 `_tool_matrix_parse` 导入 `SourceType`、`ToolInfo` 与三解析辅助，并经 ADR-079 自举块导入 `_common.load_cache`/`save_cache`。

替身面与既有依赖核查（落盘前实测）：

- 常量替身面：`tests/test_update_ai_tool_matrix_loaders.py` 以字符串 patch 替换门面 `CONFIG_PATH` 两处（24、31 行）与 `CACHE_PATH` 两处（45、52 行），`tests/test_update_ai_tool_matrix.py:252` 与 `tests/test_update_ai_tool_matrix_checks.py:200` 各替换 `CACHE_PATH` 一处。被替换常量仅在装载簇方法内读取，方法迁入子模块后若读子模块全局将静默失效。
- 既有函数内导入依赖：`_tool_matrix_cli.py` 以 `TYPE_CHECKING` 块导入 `ToolMatrixUpdater`（10 行），并在 `_handle_update`（36 行）与 `_handle_report`（47 行）函数体内自门面导入 `logger`。该依赖现已成立且不参与本次拆分，拆分落点不得破坏门面 `logger` 与 `ToolMatrixUpdater` 两名的可达性。
- 直接导入面：测试文件群自门面导入 `ToolMatrixUpdater`、`ModelInfo` 及装载与检查簇方法所用符号。`main` 为异步入口，经 `-m tools.scripts.update_ai_tool_matrix --check` 由本地镜像门禁拉起（`local_ci_mirror.py:149`），另有脚本路径与知识策展代理的命令行消费。

窗口前提：行数阈值口径以 ADR-102 纠偏为准，生效文件上限 300 行，逐文件目标 ≤300 行，原文件基线 1 条 `structure` 存量随拆分删除且禁新增存量（ADR-102 决策 2）。patch 面通则沿 ADR-103/110 门面解析先例。逐字搬移等价性以符号集合核对加定向测试证明。

## 决策

1. **门面留常量、入口与既有导入**：`update_ai_tool_matrix.py` 重写为门面，保留原 docstring、ADR-079 自举块、`logger` 与三路径常量、`ModelInfo`、`ToolMatrixUpdater` 类对象装配、`main`，以及自 `_tool_matrix_cli` 的四符号导入形态逐字不变。类以混入组合装配，门面 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态）。
2. **类按域逐字切分**：`ToolMatrixUpdater` 二十二方法按上述四簇逐字迁入子模块，方法体零改动，仅子模块头文件按实测全局引用补齐导入（`_tool_matrix_parse` 五符号、`_common` 两缓存函数、`CONFIG_PATH`/`CACHE_PATH` 例外见决策 3）。版本检查簇的网络与子进程调用点归属原方法不变，不在本 ADR 新增超时或重试语义。
3. **路径常量经门面解析**：装载簇方法读取 `CONFIG_PATH`、`CACHE_PATH` 一律改走门面解析（沿 ADR-103 决策 2 与 ADR-110 通则，运行期读取门面当前属性），使既有六处字符串常量替身在子模块调用点生效。`MATRIX_PATH` 在本草稿起草时未见测试替身，整合时须全仓复核其替身面并回填，有替身则同等经门面解析，无替身则登记关闭。
4. **既有依赖零触碰**：`_tool_matrix_cli.py` 的 `TYPE_CHECKING` 导入与两处函数内 `logger` 导入为既有形态，本次拆分不修改该文件，门面保留 `logger` 与 `ToolMatrixUpdater` 两名即保全该依赖。`_tool_matrix_parse` 与 `_common` 两支既有 helper 同样不移动，子模块按需导入。
5. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）。一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 22 方法加 `ModelInfo` 加四常量加 `main`）与定向测试证明（沿 ADR-103 决策 5）。

## 后果

- ✅ 498 行单文件收敛为门面加域子模块，CLI 四符号导入与两支既有 helper 依赖零触碰，导入面与双运行形态逐字保全。
- ⚠️ 常量替身面共六处，集中于装载簇调用点：静默失效风险由决策 3 的门面解析关闭，关闭证据须以装载路径行为断言为准，未复验前不得宣称保全。
- ⚠️ `_tool_matrix_cli` 函数内导入 `logger` 依赖门面名可达，门面若改名或延迟绑定将回退为导入失败，整合冒烟须覆盖 `--report` 与 `--update` 两条经该模块的路径。
- ⚠️ 类方法名与 `_common.load_cache`/`save_cache` 同名近似，子模块导入时须防全局名遮蔽，落盘时以实测引用回填。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（patch 面经门面解析通则）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）
- ADR-079：统一路径引导（双运行形态自举块先例）

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 96 行、`_tool_matrix_models.py` 29 行（`ModelInfo` 整类）、`_tool_matrix_load.py` 105 行、`_tool_matrix_checks.py` 173 行、`_tool_matrix_update.py` 120 行、`_tool_matrix_report.py` 117 行，全部 ≤300 行。定向三文件 42 passed 并入四路合并 276 passed；`ruff check`/`format --check`/`mypy` 六文件与全组五检查全绿；`-m --help`/`--check` 退出 0；既有 `_tool_matrix_cli.py`/`_tool_matrix_parse.py` 零改动。常量替身逐条活体关闭：字符串 patch 门面 `CONFIG_PATH`/`CACHE_PATH` 后配置与缓存加载及 `_save_cache` 写回均到达替身路径（`{z: 3}` 落盘断言），全仓未见 `MATRIX_PATH` 测试替身但落盘同等经门面解析（加载、写入、报告三点函数内读取门面当前属性）。`_common.load_cache`/`save_cache` 与同名方法无遮蔽（子模块头导入各就其位，定向行为断言绿）。
- 基线：本文件 1 条 `structure` 存量已随拆分删除，子模块零新增存量；全波 `quality-gate --full` 431 通过 0 失败，`baseline recompute` 44 条/33 文件（48/37→44/33）。
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：`MATRIX_PATH` 全仓无测试替身、落盘同等经门面解析（关）；子模块行数与归属已实测回填（关）；`_common` 缓存函数与同名方法无遮蔽（关）；基线条目已删并复算一致（关）。
