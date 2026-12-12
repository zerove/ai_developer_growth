# ADR-111: adg_cli/check 拆分（收集/逐文件/并行三域切分、并行异常语义保全、guard 登记迁移）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/adg_cli/check.py`（635 行，23 个顶层符号）拆为门面与域子模块：收集域（`_collect_files`/`_collect_directory_files`/`_passes_skip_filters`/`_is_checkable_language_file`/`_apply_exclude_filters`/`_collect_check_files`/`check_directory`）、逐文件检查域（`_check_ast_semantic`/`_check_python_complexity`/`check_file`/`_check_anti_patterns`/`_check_pattern`/`_is_pattern_excluded`/`_scan_multiline`/`_scan_line_by_line` 与 Rust/doc 相关三辅助/`_match_pattern`）、并行入口域（`_run_checks`/`_make_check_error_issue`/`_check_file_cached_worker`/`_check_files_parallel`）；`adg_cli/__init__.py` 的 `_LAZY_GROUPS` 登记（14-24 行本文件九符号）经门面再导出不变。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`check.py` 635 行，23 个顶层函数（无类、无模块级赋值），自 `_check_ast_semantic`（33 行）至 `_match_pattern`（631 行）按三簇成形——逐文件检查簇（33-339 行，11 函数，含 `_check_pattern` 与 Rust doc/error-context 辅助）、目录入口与收集簇（342-406 行 `check_directory`/`_collect_files`/`_run_checks`）、错误构造与并行簇（409-501 行 `_make_check_error_issue`/`_check_file_cached_worker`/`_check_files_parallel`）、收集过滤簇（504-635 行，5 函数）。模块头导入 `_common.walk_files`、`adg_cli._cache` 三符号、`adg_cli._check_paths` 两符号、`adg_cli.core`/`detect`/`git` 三组符号、`app_config.get_setting` 与 `regex_cache.guard_pattern`（30 行）。

直接导入面核查（落盘前实测，与主会话初步结论一致并补全）：

- 测试直引：`tests/test_adg_cli_exclude_and_line_excludes.py:16-20` 导入 `_collect_check_files`/`_is_test_file`（后者真源在 `_check_paths`，经本文件再导出）/`check_file`；`tests/test_adg_cli_rust_doc_comments.py:7` 与 `tests/test_adg_cli_rust_error_context.py:7` 导入 `_check_pattern`；`tests/test_check_engine_contract.py:12` 导入 `check_directory`；`tests/test_rules_liveness.py:26` 与 `tests/test_property_chaos.py:10` 导入 `check_file`；
- 模块绑定面：`tests/test_check_error_propagation.py:37` 以 `from tools.scripts.adg_cli import check as chk` 绑定本模块并锁定 `_check_files_parallel` 异常传播语义——worker 抛异常时不静默剔除，改生成 `check-error` error 级 Issue 并打印 Warning 至 stderr（444-501 行，ADR-078 既有裁决）；`tests/test_redos_guard.py:44` 以 `adg_check` 绑定本模块并经 `monkeypatch.setattr(module, "guard_pattern", ...)` 替换 `guard_pattern` 引用；
- 源码消费方：`tools/scripts/adg_cli/commands/cmd/_shared.py:9-16` 自本文件导入六符号（`_check_files_parallel`/`_check_python_complexity`/`_collect_check_files`/`_make_check_error_issue`/`check_directory`/`check_file`）；`tools/dashboard/__init__.py:18` 导入 `check_directory`；`tools/scripts/adg_cli/__init__.py` 的 `_LAZY_GROUPS` 登记本文件九符号经 PEP 562 懒加载再导出。拆分后上述导入面必须逐字不变；
- guard 计数登记：`tests/test_redos_structural_coverage.py:63` 以 `GUARDED_MODULES["tools/scripts/adg_cli/check.py"] = 4` 登记本文件最小守卫次数四处，AST 实测四处调用点为 199（`exclude_patterns`）/225（`main/multiline`）/326（`exclude_lines` 过滤）/327（`main/line`）行，均位于逐文件检查簇。拆分后计数须随真源迁移（见决策 3）。
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除，新代码不进存量。

## 决策

1. **三域逐字切分**：按上述三簇逐字迁入子模块，函数体、docstring、常量引用零改动，仅每子模块头文件按实测全局引用补齐导入（`_cache` 三符号、`core`/`detect`/`git` 三组、`walk_files`、`get_setting`、`guard_pattern` 按域分派）。`check.py` 重写为门面，自子模块显式再导出 23 符号并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态）；`_shared.py` 六符号导入、`dashboard` 导入与 `_LAZY_GROUPS` 九符号登记零改动；
2. **`_check_files_parallel` 语义逐字保全**：并行入口域整段迁入独立子模块，`ProcessPoolExecutor` 提交/收集、`_make_check_error_issue` 异常升格、cache 命中计数（`hits`/`misses`/`degraded` 累加）与空文件短路（`if not files: return []`）逐字不变；`_check_file_cached_worker` 必须保留为模块级可 pickle 函数，其所在子模块路径变化时进程池目标引用须同步复核（`executor.submit` 以函数对象提交、非按名查找，预期无影响但须以定向测试复验）。`tests/test_check_error_propagation.py` 对 `chk._check_files_parallel` 的绑定经门面再导出保全；
3. **guard 登记迁移留痕**：四处 `guard_pattern` 调用点随逐文件检查簇迁入同一子模块（不得拆散至两文件）；整合时将 `GUARDED_MODULES` 中本文件条目迁移至真源子模块路径并按落盘实测回填逐文件计数（预期为四处集中于一文件，整合实测为准，不得预断），迁移须在测试文件中留痕注释说明真源路径变更（沿 `tests/test_redos_structural_coverage.py:75-80` ADR-100/106 清单迁移先例）。门面不保留 `guard_pattern` 调用点，`guard_pattern` 名由门面再导出保 `test_redos_guard.py` 的 monkeypatch 面；
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 23 函数 = 门面与子模块集合）与定向测试证明（沿 ADR-103 决策 5，本文件无 patch 面陷阱型解析需求，`guard_pattern` 除外见决策 3）。

## 后果

- ✅ 635 行单文件收敛为门面 + 三域子模块，`_shared.py`/`dashboard`/`_LAZY_GROUPS` 导入面零改动；
- ⚠️ 并行进程池的 worker 函数跨模块后 pickle 路径变化：须以 `test_check_error_propagation` 与并行路径定向测试复验（决策 2），未复验前不得宣称并行面已保全；
- ⚠️ guard 计数台账随真源迁移：`GUARDED_MODULES` 逐文件计数待整合实测回填（决策 3），迁移前该条登记仍指向门面文件；
- ⚠️ `test_cov_tool.py:51` 以字面量断言本文件路径映射模块名（`_file_to_module`），门面路径不变故不受影响，整合时顺带复核。

## 相关决策

- ADR-103：supply_runner 拆分（门面 `__all__` 形态、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-100：auto_fix 一级拆分（守卫真源迁移与清单同步先例，`test_redos_structural_coverage.py:75`）
- ADR-106：rule_loader 守卫真源迁移先例（同上清单 79-80 行）
- ADR-078：并行检查异常升格为 `check-error` Issue（`_check_files_parallel` 既有裁决）

## 验证

- 整合复验通过。命令：`python -m pytest tests/test_adg_cli_exclude_and_line_excludes.py tests/test_adg_cli_rust_doc_comments.py tests/test_adg_cli_rust_error_context.py tests/test_check_engine_contract.py tests/test_check_error_propagation.py tests/test_rules_liveness.py tests/test_property_chaos.py tests/test_redos_structural_coverage.py tests/test_redos_guard.py -q`；定向八文件全过（车道工报告，主会话集成批复跑一致）。
- 异常传播：`test_check_error_propagation.py` 全过（并行域 `_check_files_parallel` 对 worker 异常的传播语义逐字保全，含 cache 计数路径）。
- guard 登记迁移：`tests/test_redos_structural_coverage.py` 的 `GUARDED_MODULES` 由 `"tools/scripts/adg_cli/check.py": 4` 改为 `_check_per_file.py: 2` + `_check_line_scan.py: 2`（门面 0、collect 0、parallel 0、paths 0，合计仍 4），随真源迁移并在测试内留 ADR-111 注释；全仓无 `tools.scripts.adg_cli.check.*` 字符串 patch，另有二属性替换面均经门面解析（`test_check_error_propagation.py:80` 替门面 `check_file`、`test_redos_guard.py` spy 替门面 `guard_pattern`，冒烟证实效）。
- 符号集合核对：原 AST 23 函数按域归属（逐文件 7、行扫描 4、并行 5、收集 7）无遗漏；`_check_paths.py`（30 行）持 `_build_exclude_patterns`/`_is_test_file` 两路径助手，门面与 collect 均自其导入。门面 `__all__` 46 符号（23 函数 + 23 原导入名），与子模块逐一 `is` 同一，主会话独立复核无缺失。
- `ruff check` + `ruff format --check` + `mypy` 六文件全绿。
- `ai_quality_gate.check_file` 五检查六文件全过、0 issues；行数实测：门面 152、`_check_collect` 179、`_check_line_scan` 134、`_check_parallel` 173、`_check_paths` 30、`_check_per_file` 239（全 ≤300）。
- `baseline recompute`：本文件 structure 条目已随六拆统一删除（基线 54/43→48/37，见 ADR-115 基线节），零新存量。
- 远程 CI 以推送后新 run 结果为准。
