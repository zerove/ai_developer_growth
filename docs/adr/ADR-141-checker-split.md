# ADR-141: checker 拆分（仅 4 函数、`check_directory` 102 行为最长、既有八子模块零触碰、rules_engine 再导出消费面保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/checker.py`（原 343 行，仅 4 函数）拆为门面与域子模块；门面保留 `check_directory`/`check_file` 等既有再导出面；既有 `_checker_arch`/`_checker_cache`/`_checker_file`/`_checker_linters`/`_checker_markers`/`_checker_noqa`/`_checker_rules`/`_checker_workers` 八子模块零触碰。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 343 行版本为准）：仅 4 个顶层函数——`_check_with_cache`（51 行）、`_check_files_serial`（40 行）、`_check_files_parallel`（75 行）、`check_directory`（102 行为最长，含单行/目录分流与进度回调编排）。本文件头部主体为对既有子模块的分行再导出（arch 1、cache 3、file 9 含 `check_file`、linters 3、markers 9、noqa 4、rules 1），`_checker_workers` 两符号为函数内惰性导入（`checker.py:201`，避 `checker → _checker_workers → checker` 环），另自 `.models` 导入 `CheckResult`/`Issue`、自 `.rule_loader` 导入 `load_rules_for_language`。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：全仓无对 `rules_engine.checker` 的字符串 patch 面，消费一律经导入面到达且面广——`rules_engine/__init__.py:38` 再导出 `check_directory`/`check_file` 面为包级公共 API；`_supply_fix.py:21` 函数内导入 `check_directory`/`check_file`；`perf_benchmark.py:26` 导入 `check_directory`（串行/并行双基准）；另 `pattern_learner`、`_performance_cache`、`quality_trends`、`_hooks_runner_language`、`hooks/_phase_runner_commands` 及 `validators/pipeline.py`（导入 `_filter_suppressed_issues` 再导出面）均为真实消费点。拆分后上述导入面与再导出面须逐字不变，`check_directory`/`check_file` 须仍自门面可导入、同一对象；
- 既有八子模块零触碰（硬约束）：`_checker_arch`/`_checker_cache`/`_checker_file`/`_checker_linters`/`_checker_markers`/`_checker_noqa`/`_checker_rules`/`_checker_workers` 内容与被导入路径全部不变；本文件余体仅四函数编排逻辑，拆分后子模块继续自该八真源导入，禁止复制其逻辑；
- 域划分（以拆分前函数面为准）：缓存单检域（`_check_with_cache`）、文件批检域（`_check_files_serial`/`_check_files_parallel`）、目录编排域（`check_directory`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量（文件超过 N 行 1 条）随拆分删除。

窗口前提（本窗六拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前波六、波七 ADR-128~135 已收敛 8 文件、基线降至 37/25，本波为清存量最后六个超 300 行文件之一。

## 决策

1. **门面留编排器对外形态**：`checker.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 4 函数及八既有子模块的全部既有再导出符号（重点保 `check_directory`/`check_file` 与 `_filter_suppressed_issues` 面），并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。`rules_engine/__init__` 再导出行与各函数内导入零改动；
2. **既有八子模块零触碰（本文件硬约束）**：八子模块符号真源、文件内容与被导入路径全部不变；新子模块继续自该八真源按既有分行清单导入，不得把任一符号迁入或复制至新子模块；门面既有再导出行逐行保全（登记未决项 U141-1）；
3. **按域逐字迁入子模块**：缓存单检域、文件批检域、目录编排域按域逐字迁入子模块，函数体零改动（`check_directory` 102 行整段同行迁移，禁止拆散串行/并行分流与缓存分流次序），仅每子模块头文件按实测全局引用补齐导入；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U141-2）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（4 函数与门面再导出全集等于门面与子模块集合）与定向测试证明。

## 后果

- ✅ 343 行单文件收敛为门面加三域子模块，`rules_engine` 包级与跨模块六处消费面零改动；
- ⚠️ 本文件消费面最广：门面再导出清单任一漏列（尤其 `_filter_suppressed_issues` 私有再导出面）将致 `validators/pipeline` 等远端断链，须头部导入清单逐行核对（决策 1）；
- ⚠️ `check_directory` 102 行含缓存命中、串行与并行三路分流，拆散重排将致结果顺序或缓存语义漂移，须整段同行并以串行/并行双路径复验；
- ⚠️ 八既有子模块若被误复制将生双真源漂移，须单源定点（决策 2）。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-127：semantic_checker 拆分（既有子模块零触碰、消费面保全先例）
- ADR-136：arch/dependency_graph 拆分（同批架构消费面，`_checker_arch` 经 `.arch` 导入）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（343 行，原仅 4 函数）：
  - 门面 `tools/scripts/rules_engine/checker.py` 67 行，零函数体，纯再导出（重点保 `check_directory`/`check_file`、八子模块全部既有再导出符号与 `_filter_suppressed_issues` 面）；
  - `_checker_directory.py` 229 行 7 定义：目录编排域（`check_directory` plus 五个逐字辅助 `_empty_stats`、`_fill_stats`、`_dispatch_checks`、`_effective_jobs`、`_finish_directory` 与 `_facade_attr`）；`check_directory` 本体由 102 行收至 61 行（span 50 行内），拆段逐字抽出而非重排串行/并行分流；
  - `_checker_runner.py` 205 行 4 定义：批检域（`_check_with_cache`、`_check_files_serial`、`_check_files_parallel`）与 `_facade_attr`；`_check_with_cache` 经门面解析 `check_file`/`_check_with_cache` 保替身面；`check_file` 仍源自既有 `_checker_file`（`__module__` 不变）；
  - 八既有子模块 `_checker_arch`、`_checker_cache`、`_checker_file`、`_checker_linters`、`_checker_markers`、`_checker_noqa`、`_checker_rules`、`_checker_workers` 零触碰，`git diff` 为空；HEAD 符号集合核对：4 函数零缺失；
- 替身面复核（U141-1 关闭）：起草时「全仓无字符串 patch」经整合实测更正为 1 处真实面——`tests/test_adg_checker_refactor.py:231` 以 `patch("tools.scripts.rules_engine.checker._check_with_cache")` 打门面并断言命中。活体：门面 `_check_with_cache` 替身同一性成立，`_check_files_serial` 经门面当前绑定解析命中；`check_directory`/`check_file` 与 `rules_engine` 包再导出为同一对象，六处消费面导入可达；
- 收窄一处（整合中主会话处置）：`_checker_directory._dispatch_checks` 的 `rules`/`store` 起草为裸 `Any`，触发基线 `type:使用 Any 类型` 2 条新存量风险。主会话参照 `_checker_runner` 既有契约收窄为 `dict[str, Any] | None` 与 `CheckStore | None`（`TYPE_CHECKING` 导入），计数归零，基线零新增存量；收窄后三查与联合定向均绿。此为波八唯一基线新存量预处置，其余五拆零新增；
- 计划命令复跑（U141-3 关闭）：门面加子模块 `ruff format` 先行，`ruff check`、`ruff format --check`、`mypy` 均零问题；定向 `tests/test_adg_checker_refactor.py`、`tests/test_checker_workers.py`、`tests/test_check_directory_skipped.py` 与六文件族联合复验 190 例全绿；串行/并行双路径由定向覆盖；
- 基线（U141-4 关闭）：`tools/scripts/rules_engine/checker.py` 的 `structure:文件超过 N 行` 1 条随拆分删除，零新增存量；全波基线 37/25 降至 30/19（基线文件 7 条 structure 条目删除）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：U141-1 至 U141-4 全部关闭（非阻塞）。
