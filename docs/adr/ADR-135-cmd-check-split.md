# ADR-135: cmd_check 拆分（16 函数按域分居含入口 cmd_check、字符串 patch 11 处打门面两加载函数）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/adg_cli/commands/cmd/cmd_check.py`（原 406 行）拆为门面与域子模块；门面保留 `cmd_check` 入口、16 个函数对外形态与对 `_shared` 的加载面再导出点。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 406 行版本为准）：函数面（`_resolve_jobs`、`_handle_post_check_actions`、`_strict_custom_rule_ids_enabled`、`_validate_custom_rule_id`、`_sanitize_custom_rule_patterns`、`_normalize_custom_rule`、`_apply_severity_overrides`、`_load_and_merge_rules`、`_resolve_cache_db_path`、`_build_cache`、`_cache_meta`、`_output_results`、`_prepare_check_config`、`_run_checks`、`_run_complexity_checks`、`cmd_check`，共 16 个函数）；导入面（自同包 `._shared` 导入 `load_rules_for_language`、`load_framework_rules` 等及自 `adg_cli._cache` 导入缓存符号）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：字符串 patch 共 11 处打门面两加载函数——`tests/test_adg_cli_v2_main.py` 与 `tests/test_adg_cli_v2_commands.py` 以字符串 patch 替换 `tools.scripts.adg_cli.commands.cmd.cmd_check.load_rules_for_language`（10 处）与 `cmd_check.load_framework_rules`（1 处）；被替换名须在拆分后仍经门面当前属性被真实调用点（`_load_and_merge_rules` 等）解析，禁止改为子模块直引 `_shared` 真源绕过门面；
- 域划分（以拆分前函数面为准）：规则加载域（`_strict_custom_rule_ids_enabled`/`_validate_custom_rule_id`/`_sanitize_custom_rule_patterns`/`_normalize_custom_rule`/`_apply_severity_overrides`/`_load_and_merge_rules`）、缓存域（`_resolve_cache_db_path`/`_build_cache`/`_cache_meta`）、执行与输出域（`_run_checks`/`_run_complexity_checks`/`_output_results`/`_handle_post_check_actions`）、入参编排域（`_resolve_jobs`/`_prepare_check_config`/`cmd_check`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前六波 ADR-110~131 已收敛 24 文件，本波为第三批清零的四文件之一。

## 决策

1. **门面留检查命令对外形态**：`cmd_check.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `cmd_check` 入口及 16 个函数，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。`cmd_check` 既有导入面与签名逐字不变；
2. **字符串 patch 面保全（本文件硬约束）**：11 处字符串 patch 所指两加载函数在拆分后必须仍经门面属性被规则加载域真实调用点解析；门面须以可被 patch 替换的属性面暴露 `load_rules_for_language` 与 `load_framework_rules`，规则加载域调用点须经门面解析或等价的门面属性读取路径，不得在子模块内直引 `._shared` 同名符号（沿 ADR-103/110/130 门面解析通则）；
3. **按域逐字迁入子模块**：规则加载域、缓存域、执行与输出域、入参编排域按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；`cmd_check` 编排顺序逐字保全；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U135-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对与定向测试证明（登记未决项 U135-2）。

## 后果

- ✅ 406 行单文件收敛为门面加域子模块，adg_cli 检查命令消费面零改动；
- ⚠️ 两加载函数若改为子模块直引 `._shared` 将致 11 处 patch 静默失效而测试假绿，须全量复验（决策 2）；
- ⚠️ 规则加载与缓存域互调点（签名计算、严格模式校验）落点错误将致缓存失效或严格校验绕过，须结构性调用点逐一清点；
- ⚠️ `_DEFAULT_JOBS` 等模块常量须单源定点，禁止复制。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-130：basic_checks 拆分（字符串 patch 面经门面解析保全先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `cmd_check.py` 406→135 行 + `_cmd_check_rules` 149 + `_cmd_check_cache` 89 + `_cmd_check_exec` 172，全部在 300 行上限内；16 符号门面零缺失，`_DEFAULT_JOBS=4`、`_RULE_DISABLE_VALUES={'off','ignore','disabled'}` 一致；
- 替身面结论：字符串 patch 11 处（`load_rules_for_language` 9 + `load_framework_rules` 1 及同文件余 1）经门面解析，活体 `patch.object` 后 `_load_and_merge_rules` 命中替身 True；另保全 `check_file`/`FileCheckCache`/`get_setting`/`_run_checks` 四面经门面解析；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（22 文件）全绿、最大 172 行；定向 `test_adg_cli_v2_main` + `test_adg_cli_v2_commands` 37 passed，加测替身五文件 66 passed；
- 结构检查与基线对应关系：基线结构文件条目 1 条删除，无新增；全波基线 41/29 → 37/25，四文件条目全删、零新增；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U135-1 各域子模块落点与最终行数以本节回填闭合；U135-2 loader 解析经活体验确认；U135-3 替身余面以本节回填闭合；U135-4 行数与基线对应关系以本节回填闭合。U132~U135 全部关闭为非阻塞。
