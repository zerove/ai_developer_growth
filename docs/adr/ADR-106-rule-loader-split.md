# ADR-106: rule_loader 巨型拆分（危险模式校验/缓存/加载/合并四分、门面保 patch 面与可变状态单真源）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/rules_engine/rule_loader.py`（730 行）拆为门面 149 行 + 六子模块：`_rule_loader_guard.py` 143 行（危险模式校验与规则 ID 校验）、`_rule_loader_cache.py` 148 行（内存/磁盘缓存）、`_rule_loader_loading.py` 245 行（生成规则/哈希/通用与语言规则/内嵌规则）、`_rule_loader_custom.py` 128 行（自定义规则）、`_rule_loader_domain.py` 83 行（域发现与加载）、`_rule_loader_entry.py` 83 行（`load_rules`/`load_rules_for_language`/`get_language_rules` 入口）；`tests/test_redos_structural_coverage.py:79-80` 守卫计数登记已迁移至 `_rule_loader_guard.py`（决策 5 定稿）

## 背景

`rule_loader.py` 730 行。本 ADR 起草时 AST 复核：顶层符号 41 项（含导入绑定计入可达面，对外主会话口径 37 项），按段分族：危险模式校验（`_pattern_is_dangerous`/`_pattern_is_invalid`/`_strict_custom_rule_ids_enabled`/`_has_invalid_rule_id`/`_drop_dangerous_patterns` 与 `_DANGEROUS_PATTERN_LOGGED`，约 46-165 行）、磁盘/内存缓存（`_GENERATED_RULES_CACHE`/`_RULE_CACHE`/`_FILE_HASH_CACHE`/`_CACHE_DIR_ENV`/`_DEFAULT_DISK_CACHE_DIR`/`_DISK_CACHE_DIR`/`_DISK_CACHE_FILE` 与 `_disk_cache_lock`/`_load_disk_cache*`/`_save_disk_cache*`/`_rules_hash_cached`/`_load_common_rules_cached`/`_merge_common_rules`/`_load_universal_rules_cached`，约 170-397 行）、规则加载（`_rules_hash`/`_load_common_rules`/`_load_universal_rules`/`_try_load_yaml`/`_load_language_rules_with_fallback`/`load_rules`/`_get_embedded_rules`/`load_rules_for_language`/`_find_active_domains`/`_load_domain_rule_file`/`load_domain_rules`/`get_language_rules`，约 387-730 行）、自定义合并（`load_custom_rules`/`_load_single_custom_file`/`_merge_rules`/`_merge_dict_or_list_section`，约 518-622 行，与加载段交错）。头部自 `tools.scripts._common` 绑定 `rules_dir` 及 `_file_hash`/`_load_cache`/`_save_cache` 等再导出符号（17-37 行），并导入 `guard_pattern`（`regex_cache`，39 行）。

拆分面核查（本 ADR 起草时 grep/AST 复核，与主会话初步实测一致）：

- `tests/test_rule_loader.py` 以 `mock.patch("rules_engine.rule_loader._DISK_CACHE_FILE"/"_DISK_CACHE_DIR", ...)` 替换门面属性（118、124、131、136、137、144 行），并自门面导入 `_RULE_CACHE`（254、320、338 行）；
- `tests/test_rule_loader_disk_cache.py:32-33`、`tests/test_rule_loader_public_api.py:76-77` 以 `monkeypatch.setattr(rule_loader, "_DISK_CACHE_DIR"/"_DISK_CACHE_FILE", ...)` 替换门面属性，后者另以 `monkeypatch.setattr(rule_loader, "rules_dir", ...)` 替换（188、222、230 行）；
- `tests/test_rule_loader_rules_hash.py:136` 同样以 `monkeypatch.setattr(rule_loader, "rules_dir", ...)` 替换，其注释（131-132 行）明示须 mock 门面绑定而非 `_common.rules_dir`；
- `tests/conftest.py:88-103` 导入 `tools.scripts.rules_engine.rule_loader`，以 `rule_loader._CACHE_DIR_ENV` 做 `setenv`（99 行），并处理 `rules_engine.rule_loader` 别名模块对象；
- `tests/test_redos_structural_coverage.py:79` 的 `GUARDED_MODULES` 将本文件 `guard_pattern` 守卫计数锁定为 1（清单语义为精确值，见决策 5）；
- 另有直引面：`test_rule_loader_cache_concurrency.py`、`test_rule_loader_file_hash.py`、`test_rule_loader_yaml_merge.py`、`test_pipeline_checker_ruleloader*.py`、`test_rules_engine_complexity.py`、`test_redos_guard_autofix.py`（导入 `_drop_dangerous_patterns`）、`test_redos_guard_wiring.py`（patch `load_rules_for_language`）、`test_adg_cli_exclude_and_line_excludes.py`、`test_integration_pipelines.py`、`test_rules_liveness.py` 等自门面导入，门面导入面须逐字保全。

行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），本次逐文件目标 ≤300 行、代码评审目标 ≤285 行（含头文件余量）。本文件难点不在搬运而在 patch 面与模块级可变状态。

## 决策

1. **四域逐字搬移**：按上述段界逐字迁入同目录子模块，函数体、docstring、既有注释零改动，仅每模块头文件按实测全局引用补齐导入；依赖方向单向（校验域不依赖缓存/加载域，缓存域为加载域上游，合并域依赖加载域结果类型），无循环。函数集合核对：原 31 顶层函数逐字迁移，集合等值断言通过，无跨模块重名；
2. **模块级可变状态单真源 + 调用时门面解析**：`_RULE_CACHE`、`_FILE_HASH_CACHE`、`_GENERATED_RULES_CACHE`、`_DISK_CACHE_DIR`、`_DISK_CACHE_FILE`、`_CACHE_DIR_ENV` 等只存于其真源子模块一处，门面以导入绑定同一对象再导出，不复制值；子模块内涉及上述可变状态的调用点改为调用时经门面解析当前属性（同 ADR-100/101/103 先例），以保 `mock.patch`/`monkeypatch.setattr` 门面替换真实生效（落盘形态：子模块 `_facade()` 解析 `sys.modules[f"{__package__}.rule_loader"]` 当前模块对象，相对导入使子模块实例随门面别名，保原双别名隔离语义；冒烟：门面 `setattr` 替换 `_DISK_CACHE_DIR`/`_DISK_CACHE_FILE` 至临时目录后缓存往返得 `{'k': {'v': 1}}`，替换真实生效）。注意区分两类状态：字典类缓存（`_RULE_CACHE` 等）保同一对象即可（见决策 4），路径类标量（`_DISK_CACHE_DIR`/`_DISK_CACHE_FILE`）靠赋值替换，必须调用时解析；
3. **`rules_dir` 调用时解析**：`rules_dir` 自 `_common` 的绑定保留在门面命名空间（测试直替换门面 `rules_dir`，见背景），加载子模块四个调用点（`_rules_hash`/`_load_common_rules`/`_load_universal_rules`/`load_rules` 及 `load_domain_rules` 尾部，AST 实测 395、403、410、495、716 行）改为调用时经门面解析，不在子模块顶层绑定后直用；
4. **`_RULE_CACHE` 同一对象保全**：`test_rule_loader.py` 自门面导入 `_RULE_CACHE` 并以对象内容断言；拆分后门面再导出的须与真源子模块为同一 `dict` 对象（`is` 同一），不得在门面复制或重建。整合时以冒烟断言复验（见验证）；
5. **守卫计数迁移（已裁决定稿）**：`guard_pattern` 调用点随危险模式校验域迁入 `_rule_loader_guard.py`（AST 实测：门面含计数调用 0、guard 子模块 1、其余五子模块各 0）。处置走分支二：计数登记迁移至子模块路径并删门面条目——主会话已改 `tests/test_redos_structural_coverage.py` 第 79-80 行为 `"tools/scripts/rules_engine/_rule_loader_guard.py": 1`（带 ADR-106 溯源注释，沿 `_auto_fix_regex.py` 先例形态），复跑 `test_redos_structural_coverage.py` 30 passed。此项为测试清单变更，随本 ADR 同批落地（ADR-106 提交含该测试文件）；
6. **基线不新增、门面形态与迁移脚本**：新代码不进存量（沿 ADR-102 决策 2 口径），落盘后以 `baseline recompute` 复验一致（本波三拆统一复算：54 存量/43 文件，门面三文件结构条目删除、零新存量）；门面以 `__all__` 声明再导出意图、不用 `noqa` 豁免 F401（沿 ADR-099/103 门面形态），原 `_file_hash`/`_load_cache`/`_save_cache` 意外再导出面一并保全（同 ADR-105 决策 7）；一次性迁移脚本执行后删除（沿 ADR-103 决策 5）。

## 后果

- ✅ 730 行单文件收敛为门面 149 行 + 六子模块（83-245 行），全部 ≤300 行生效阈值；`__all__` 51 项，门面显式绑定再导出、无 F401 豁免；
- ⚠️ 路径类标量与 `rules_dir` 靠门面解析（决策 2、3）：漏改一个调用点，测试替换静默失效而真实代码照常运行，须以定向测试复验（`test_rule_loader*.py` 全族）而非冒烟通过即放行；
- ⚠️ 守卫计数登记迁移（决策 5 定稿）：`GUARDED_MODULES` 精确值语义下，本拆分提交与登记迁移必须同批落地，单独回滚任一侧即红；
- ⚠️ `conftest.py` 的别名模块处理（99-103 行）与双模块对象问题为既有约束，拆分不改变，子模块新增相对/绝对导入形态须与门面一致，不得引入第三种模块身份。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析、基线不新增、迁移脚本删除先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-101：auto_fix 二级拆分（门面保全与 `TYPE_CHECKING` 声明块先例）
- ADR-100：auto_fix 一级拆分（`_resolve_guard` 门面解析先例）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）

## 验证

- 定向测试（分析工报告 14 文件 285 passed、2 failed；2 红即决策 5 迁移前 `test_module_still_guards`/`test_guarded_module_has_no_unwired_site` 预期红，主会话改登记后 `test_redos_structural_coverage.py` 复跑 30/30 绿）；
- 函数集合核对：原 31 顶层函数 = 子模块集合（迁移计数断言）；门面 `_RULE_CACHE is _rule_loader_cache._RULE_CACHE`、门面 `load_rules is _rule_loader_entry.load_rules`、`_drop_dangerous_patterns` 同一性冒烟通过；双别名（`tools.scripts...` 与 `rules_engine.rule_loader`）`hasattr` 全覆盖（原 stdlib 泄漏导入名 `contextlib`/`hashlib` 等未保全，全仓无引用证据）；
- `ruff check` + `ruff format --check` 与 `mypy`（门面 + 六子模块 7 文件主会话复验干净）、`ai_quality_gate.check_file` 五检查（7 文件 `passed=True`、0 issues）、`baseline recompute` 一致（54 存量/43 文件，本波三拆统一复算）；
- 守卫计数：`_pattern_is_dangerous` 仍经门面 `guard_pattern` 调用，登记迁移形态下 30/30 绿（见决策 5）；
- 远程 CI：以推送后新 run 结果为准。
