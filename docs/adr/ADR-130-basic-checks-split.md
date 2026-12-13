# ADR-130: basic_checks 拆分（静态/测试/安全三域按域切分、字符串 patch 73 处门面解析面保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/hooks/basic_checks.py`（原 457 行）拆为门面与域子模块；门面保留 lint/format/typecheck/test/security 公开入口与私有辅助对外形态。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 457 行版本为准）：子进程与静态检查簇（`_run_subprocess`、`run_lint`、`run_format_check`、`run_typecheck`、`_plugin_available`、`run_lint_files`、`run_format_files`）、增量测试选择簇（`_changed_files`、`_changed_python_files`、`_matches_module`、`_tests_for_modules`、`_uncovered_changed_modules`、`_add_behavior_tests`、`run_tests_incremental`）、全量测试与安全簇（`_setting`、`_get_test_reruns`、`_get_timeout`、`run_tests`、`_run_builtin_secret_scan`、`run_security`）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：字符串 patch 共 73 处，分布于 `tests/test_pre_push.py`、`tests/test_gate_hardening.py`、`tests/test_basic_checks_full.py`、`tests/test_hooks_runner.py`、`tests/test_basic_checks.py` 等钩子与基础检查测试文件，另有 `patch.object` 面；被替换名（`_run_subprocess` 及各公开入口等）须一律经门面当前属性解析，拆分后 73 处 patch 须逐字到达真实调用路径，不得改为子模块直引；
- 覆盖门禁与增量失败关闭测试（`test_coverage_gate_scope.py`、`test_incremental_fail_closed.py`）为跨文件消费面，易在只跑同名文件时漏检，计划清单须全列；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。前五波 ADR-110~127 已收敛 20 文件、基线降至 46/32，本波为第二批清零的四文件之一。

## 决策

1. **门面留基础检查对外形态**：`basic_checks.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `run_lint`、`run_format_check`、`run_typecheck`、`run_tests`、`run_tests_incremental`、`run_security`、`run_lint_files`、`run_format_files` 及其余经整合实测确认的公开与私有辅助符号，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **字符串 patch 面保全（本文件硬约束）**：73 处字符串 patch 与 `patch.object` 面所指名字在拆分后必须仍经门面当前属性被真实调用点解析；域内互调（公开入口调 `_run_subprocess`、增量测试调选择簇等跨域调用点）须经门面解析或等价的门面属性读取路径，不得在子模块间直引全局（沿 ADR-103/110 门面解析通则）；
3. **按域逐字迁入子模块**：静态检查域、增量测试选择域、全量测试与安全域按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；三域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U130-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对与定向测试证明。

## 后果

- ✅ 457 行单文件收敛为门面加域子模块，钩子与基础检查消费面零改动；
- ⚠️ 字符串 patch 面达 73 处为本波最大：任一被替换名改为子模块直引将致对应测试假绿或漏检，须全量复验（决策 2）；
- ⚠️ 跨域互调点（入口调子进程、增量调选择簇）落点错误将致真实路径绕过门面替换，须结构性调用点逐一清点；
- ⚠️ 配置读取（`_setting`/`_get_test_reruns`/`_get_timeout`）为三域共用辅助，须单源定点，禁止复制。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-127：semantic_checker 拆分（结构性跨域调用点经门面解析先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `basic_checks.py` 124 行 + `_basic_checks_config` 182 行 + `_basic_checks_incremental` 186 行 + `_basic_checks_resolver` 28 行 + `_basic_checks_runner` 117 行，全部在 300 行上限内；HEAD 20 个符号零缺失、`__all__` 36 项；
- 替身面结论：字符串 patch 73 处，活体 `patch("tools.scripts.hooks.basic_checks.run_lint_files")` 可达 True；`run_tests_incremental` 抽 `_incremental_cmd` 后降至 33 行，消除函数级新条目；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（16 文件）全绿、最大 272 行，联合定向 146 passed（`phase_runner_missing_path` + `regex_cache` + `redos_guard` + `auto_fix` ×3 + `basic_checks` ×2），另 `test_hooks_runner` 80 例含于三文件组 80 passed；
- 结构检查与基线对应关系：基线结构文件 1 条删除，无新增；全波基线 46/32 → 41/29，所有文件条目删除 4、仅 `_phase_runner_commands` 新登记 1 文件 2 条（预存迁移显形）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U130-1 三域子模块落点与最终行数以本节回填闭合；U130-2 字符串 patch 73 处到达性经活体验确认（可达 True）；U130-3 跨域互调点门面解析清单经整合实测确认；U130-4 行数与基线对应关系以本节回填闭合。U128~U131 全部关闭为非阻塞。
