# ADR-129: regex_cache 拆分（危险模式三簇按域切分、仅 logger 一处 monkeypatch 面、`_resolve_guard` 按 ADR-100 读门面属性）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/regex_cache.py`（原 458 行）拆为门面与域子模块；门面保留编译缓存与危险模式判定对外形态。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 458 行版本为准）：异常与守卫簇（`RegexSafetyError`、`guard_pattern`、`is_dangerous`、`get_dangerous`）、首集与重叠分析簇（`_subpatterns`、`_token_first_set`、`_forces_unique_split`、`_nested_ambiguous_repeat`、`_iter_branches`、`_literal_of`、`_in_first_set`、`_first_set`、`_disjoint`、`_pair_overlaps`、`_branches_overlap`）、危险判定与缓存簇（`_analyze_dangerous`、`_is_dangerous`、`get_compiled`、`clear_cache`、`cache_stats`、`iter_cached`、`scan_dangerous_patterns`），另含模块级 `logger`。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：全仓仅 `logger` 一处 monkeypatch 面（重灾区守卫测试以 `monkeypatch.setattr(regex_cache, "logger", ...)` 替换门面 logger 后断言告警文案），无其余字符串 patch 面；该处替换要求 `guard_pattern` 的告警经门面当前 `logger` 属性解析，拆分后必须仍到达真实路径；
- 跨模块解析先例：`tools/scripts/_auto_fix_regex.py` 的 `_resolve_guard` 按 ADR-100 在调用时读门面属性解析 `guard_pattern`（门面属性优先，支持测试 monkeypatch），本文件拆分不得改变该解析点的可见面，门面 `guard_pattern` 须保持同一可达形态；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。前五波 ADR-110~127 已收敛 20 文件、基线降至 46/32，本波为第二批清零的四文件之一。

## 决策

1. **门面留正则缓存对外形态**：`regex_cache.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `RegexSafetyError`、`get_compiled`、`guard_pattern`、`is_dangerous`、`get_dangerous`、`clear_cache`、`cache_stats`、`iter_cached`、`scan_dangerous_patterns` 与 `logger`（及经整合实测确认的再导出符号）并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变，缓存对象同一性不变；
2. **logger 替身面保全（本文件硬约束）**：`guard_pattern` 内告警须经门面当前 `logger` 属性解析（同 ADR-100 读门面属性形态），禁止子模块捕获定义期 `logger` 引用直用，确保唯一一处 monkeypatch 仍到达真实告警路径；
3. **按域逐字迁入子模块**：首集分析域、重叠判定域、危险判定与缓存域按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；三簇落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U129-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原公开符号与私有分析簇集合等于门面与子模块集合）与定向测试证明。

## 后果

- ✅ 458 行单文件收敛为门面加域子模块，守卫与缓存消费面零改动；
- ⚠️ 唯一替身面为 `logger`：若子模块直引捕获将使该处 monkeypatch 静默失效，告警断言假绿，须单点定点（决策 2）；
- ⚠️ `_resolve_guard`（ADR-100）读门面属性的跨模块解析依赖门面 `guard_pattern` 同一性，门面再导出若生成新对象将断链，须复验（决策 1）；
- ⚠️ 首集/重叠分析为纯函数簇，易误判为可随手改写，须逐字搬移并集合核对。

## 相关决策

- ADR-100：`_resolve_guard` 按门面属性解析守卫先例（本 ADR 核心援引）
- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `regex_cache.py` 157 行 + `_regex_cache_analysis` 174 行 + `_regex_cache_first_set` 113 行 + `_regex_cache_guard` 211 行，全部在 300 行上限内；HEAD 22 个符号零缺失，`RegexSafetyError.__module__` 为门面；
- 替身面结论：`_auto_fix_regex._resolve_guard()` `is` 门面 `guard_pattern` 活体 True；logger monkeypatch 面仅 1 处；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（16 文件）全绿、最大 272 行，联合定向 146 passed（`phase_runner_missing_path` + `regex_cache` + `redos_guard` + `auto_fix` ×3 + `basic_checks` ×2），另 `test_hooks_runner` 80 例含于三文件组 80 passed；
- 结构检查与基线对应关系：基线结构文件 1 条删除，无新增；全波基线 46/32 → 41/29，所有文件条目删除 4、仅 `_phase_runner_commands` 新登记 1 文件 2 条（预存迁移显形）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U129-1 三簇子模块落点与最终行数以本节回填闭合；U129-2 logger 门面解析到达性经整合实测确认（活体同一性 True）；U129-3 `_resolve_guard` 跨模块可见面保全经活体验确认；U129-4 行数与基线对应关系以本节回填闭合。U128~U131 全部关闭为非阻塞。
