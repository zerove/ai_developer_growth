# ADR-119: validate_case_study 拆分（单类按校验域切混入、双形态导入回退保全、_validate_case_study_scan 既有依赖零触碰）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/validate_case_study.py`（514 行）拆为门面与域子模块。门面保留双运行形态自举块、既有再导出名（`Severity`、`print_results`、`_adg_scan`、`_auth_check`、`_validate_all_cases`、`_validate_single_case`）与 `CaseStudyValidator` 类对象装配、`main`。子模块最终行数与逐方法归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`validate_case_study.py` 514 行，单类 `CaseStudyValidator`（55-472 行，25 方法）加 `main`（475-510 行）。类内可按校验域分四簇：章节域（`validate`、`_check_sections`、`_has_legacy_section`、`_report_legacy_or_missing`、`_check_format`）、表格与效率域（`_check_tables`、`_check_phases`、`_check_efficiency_table`、`_has_efficiency_table`、`_extract_table_rows`、`_validate_table_rows`、`_validate_boost_calculation`、`_parse_efficiency_values`、`_check_boost_accuracy`）、洞察与适用域（`_check_insights`、`_extract_insights_section`、`_extract_numbered_insights`、`_check_insights_specificity`、`_check_applicability`）、交付物与链接域（`_check_deliverables`、`_check_submission_checklist`、`_check_links`），结果累加辅助三方法（`_add_error`、`_add_warning`、`_add_new_submission_warning`）贯穿四簇。模块头导入 `_case_study_results` 三符号与 `print_results` 再导出、`_case_study_common` 五辅助、`_paths.resolve_repo_path`，并自 `_validate_case_study_scan` 再导出四符号。

双形态与既有依赖核查（落盘前实测）：

- 双形态导入回退：28-31 行以 `try` 自 `tools.scripts` 导入 `_bootstrap`（`-m` 形态），`except ModuleNotFoundError` 时直接导入 `_bootstrap`（脚本直跑形态，`path[0]` 为 `tools/scripts`），其后全部 `tools.scripts.*` 导入带 `# noqa: E402` 沿用。两种形态均为活路：`local_ci_mirror.py:146` 与两代理脚本以脚本路径直跑，测试群以包路径导入。拆分后自举块与中段导入形态须逐字保全，子模块不得另立第二套路径引导。
- 既有扫描依赖：`_validate_case_study_scan.py` 的 `_validate_single_case`（83 行）与 `_validate_all_cases`（121 行）于函数体内自门面导入 `CaseStudyValidator` 与 `print_results`，形成延迟循环导入。门面再导出类名与 `print_results` 即保全该依赖，该文件本次不修改。
- 消费面：测试群自门面导入 `CaseStudyValidator`、`Severity`（经门面再导出、真源在 `_case_study_results`），`test_validate_case_study_main.py` 以脚本路径子进程拉起验证双形态，`test_jcode_cli_round2.py:133` 以字符串 patch 替换门面 `main` 后断言 argv 转发。

窗口前提：行数阈值口径以 ADR-102 纠偏为准，生效文件上限 300 行，逐文件目标 ≤300 行，原文件基线 1 条 `structure` 存量随拆分删除且禁新增存量（ADR-102 决策 2）。patch 面通则沿 ADR-103/110 门面解析先例。逐字搬移等价性以符号集合核对加定向测试证明。

## 决策

1. **门面留自举块、再导出与入口**：`validate_case_study.py` 重写为门面，保留原 docstring、28-31 行双形态自举块逐字不变、其后中段导入的 `# noqa: E402` 形态、六个既有再导出名、`CaseStudyValidator` 类对象装配与 `main`。类以混入组合装配，门面 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态）。
2. **单类按域切混入**：`CaseStudyValidator` 二十五方法按上述四簇切混入类，结果累加三辅助随被调用簇同行或独立置于基底混入，归属以调用内聚为准且整合时回填。方法体逐字不变，仅子模块头文件按实测全局引用补齐导入（`_case_study_common` 五辅助、`_case_study_results` 符号、`resolve_repo_path`）。`legacy_mode` 与 `strict` 两开关的分支语义逐字保全，批量扫描不因新格式失败的既有裁决（扫描模块 docstring 明示）不在本次变更范围。
3. **既有依赖零触碰**：`_validate_case_study_scan` 四符号继续自门面再导出，该模块两处函数内延迟导入依赖门面 `CaseStudyValidator` 与 `print_results` 两名，本次不修改该文件。门面 `main` 的模块名替身面（`test_jcode_cli_round2.py:133` 替换门面 `main` 名）由门面保留 `main` 定义直接保全，不走子模块解析。
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）。一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 25 方法、类名、`main` 与六再导出名）与定向测试证明（沿 ADR-103 决策 5）。双形态冒烟为必备项：包路径导入与脚本路径直跑各至少一条，覆盖自举回退分支两路。

## 后果

- ✅ 514 行单文件收敛为门面加域子模块，双形态导入、六再导出名与扫描模块延迟循环依赖零改动。
- ⚠️ 自举块回退分支只在脚本直跑形态触发，包路径测试全绿不能证明该分支存活，须以脚本路径子进程冒烟关闭（决策 4）。
- ⚠️ 结果累加三辅助被四簇共同调用，混入归属若拆散将致实例方法解析缺失，整合时须以符号集合核对逐一关闭。
- ⚠️ `Severity` 经门面再导出而真源在他模块，门面漏导将令多测试文件导入期失败，此为显性失败而非静默漂移，风险相对可控但仍须复验。

## 相关决策

- ADR-103：supply_runner 拆分（逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）
- ADR-079：统一路径引导（双运行形态自举块先例）
- ADR-112：dependency_graph 拆分（按方法域切混入先例）

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 141 行、`_validate_case_study_base.py` 40 行、`_validate_case_study_structure.py` 226 行、`_validate_case_study_efficiency.py` 93 行、`_validate_case_study_content.py` 116 行、`_validate_case_study_format.py` 55 行，全部 ≤300 行。定向四文件 47 passed 加补充四文件 17 passed 并入四路合并 276 passed；`ruff check`/`format --check`/`mypy` 六文件与全组五检查全绿。方法归属：结果累加三辅助与 `__init__` 落基底混入（`strict`/`legacy_mode`/`results` 属性真源），章节与表格与阶段簇落结构域，效率表格簇落效率域，洞察/适用/交付物/清单簇落内容域，格式与链接落格式域，跨域调用以 `TYPE_CHECKING` 存根声明（非运行期桩）；30 成员 AST 逐字等价，`main` 逐字留门面故 `patch` 门面 `main` 天然到达，`__module__` 保门面。双形态活体关闭：脚本直跑与 `-m` 两路 `--help` 均退出 0（原脚本直跑既有缺陷于本拆一并修复：引导块前置至 `tools.*` 导入前），`_validate_case_study_scan.py` 零改动且其函数内延迟导入面经门面再导出可达，`__all__` 无缺失。
- 基线：本文件 1 条 `structure` 存量已随拆分删除，子模块零新增存量；全波 `quality-gate --full` 431 通过 0 失败，`baseline recompute` 44 条/33 文件（48/37→44/33）。
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：结果累加三辅助落基底混入（关）；行数与归属已实测回填（关）；中段导入分派以门面再导出与子模块头补齐落盘（关）；基线条目已删并复算一致（关）。本 ADR 验证完成，终裁以远程 CI 为准。
