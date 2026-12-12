# ADR-105: ai_quality_gate 巨型拆分（五检查/收集/输出/核心四分、门面保留 main 与 MAX_FILE_LINES 转发）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/ai_quality_gate.py`（644 → 157 行）拆为四个子模块：`_ai_quality_gate_checks.py`（五检查，300 行贴限）、`_ai_quality_gate_collect.py`（收集过滤，111 行）、`_ai_quality_gate_output.py`（运行打印，109 行）、`_ai_quality_gate_core.py`（核心分派、常量真源与 `main`，178 行）；门面保留 `main` 入口与 `MAX_FILE_LINES` 转发

## 背景

`ai_quality_gate.py` 644 行、23 个顶层函数与 5 个模块级常量（`MAX_FILE_LINES`、`_ALL_CHECKS`、`_DEFAULT_CHECKS`、`_FILE_EXTENSIONS`、`_SUPPORTED_SUFFIXES`），是 P2#2 巨型序列中质量门禁的统一入口脚本（模块同时作 CLI 脚本以 `python tools/scripts/ai_quality_gate.py` 与包上下文 `python -m tools.scripts.ai_quality_gate` 双路启动，头部 20-25 行经 `_bootstrap` 补齐路径）。结构上已按域分段：50-322 行为五项向后兼容检查（`check_annotation`/`check_structure_patterns`/`check_security_patterns`/`check_type_patterns`/`check_error_patterns` 与其辅助 `_find_function_end`/`_build_security_patterns`/`_is_valid_security_match`/`_is_valid_type_issue`），323-399 为 `check_file` 与分派辅助（`_run_check_dispatch`/`_build_file_not_found`），400-531 为参数解析、检查集决定与文件收集过滤（`_parse_args`/`_determine_checks`/`_collect_files`/`_collect_path_files`/`_filter_excluded` 及两组常量块），532-621 为运行与打印（`_run_checks`/`_print_results`/`_compute_result_counts`/`_print_json_results`/`_print_text_results`），622-644 为 `main` 与脚本入口守卫。此前已多次内部拆分（V2.20 P4 系列内联收口），但整文件仍超 300 行生效阈值二倍有余。

拆分面核查（落盘前实测）：

- 测试引用密集：`agentgrep` 于 `tests/**/*.py` 以 `ai_quality_gate` 为词检索命中 9 个文件：`test_cli_coverage.py`、`test_enforcement.py`、`test_enforcement_supplement.py`、`test_governance_auditor_full.py`、`test_jcode_cli.py`、`test_jcode_cli_round2.py`、`test_jcode_governance_auditor.py`、`test_quality_gate_file_length.py`、`test_zero_coverage_modules.py`。其中 `test_enforcement.py` 自门面导入 `check_security_patterns`/`check_type_patterns`/`check_error_patterns`（8-11 行），`test_enforcement_supplement.py` 自门面导入五项检查、`check_file` 及 `check_annotation` 等（12、137-146 行），`test_quality_gate_file_length.py` 自门面导入 `MAX_FILE_LINES` 与 `check_structure_patterns`（12 行）并以 `MAX_FILE_LINES+1`/`MAX_FILE_LINES` 构造超限与贴限用例（17、26 行）。门面导入面（五项检查、`check_file`、`MAX_FILE_LINES`）逐字保全是先决条件；
- 源码消费方：`tools/scripts/hooks/domain_checks.py` 17 行 `from tools.scripts.ai_quality_gate import check_file`，`tools/scripts/hooks_runner.py` 572 行函数内导入 `check_file` 计存量。两者均只取门面符号，子模块化零改动；
- 常量单源：`MAX_FILE_LINES`（43 行）经 `_extract_thresholds({})["max_lines_per_file"]` 转发规则引擎单源（ADR-091），注释明示「改阈值只改规则侧一处」；`_ALL_CHECKS`/`_DEFAULT_CHECKS`（441-449 行）、`_FILE_EXTENSIONS`（470-496 行）与其 suffix 派生 `_SUPPORTED_SUFFIXES`（499 行）为模块内常量块，`_determine_checks` 与 `_collect_path_files` 分别消费之。

另查明行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`，即 `MAX_FILE_LINES` 本身），500 行口径（`max_file_length`）从未接线，本次逐文件目标 ≤300 行、代码评审目标 ≤285 行（含头文件余量）。门面保全入口与既有符号、不以 `noqa` 豁免换绿的形态，沿 ADR-099/100/101/103 先例；本脚本另有测试以 `patch.object`/子模块导入方式替换的先例须以实测枚举为准（当前 grep 未见对门面五检查的逐项 patch 绑定，落盘时主会话须复核引用测试全集再定解析策略）。

## 决策

1. **四域逐字搬移**：按原段落分界逐字迁入同目录子模块，方法体、docstring 与既有 V2.20 注释零改动，仅每模块头文件按实测全局引用补齐导入（`_ai_quality_gate_helpers` 的 `_append_if_flag`/`_is_import_line`/`_is_in_string`/`_process_string_char`、`_common.walk_files`、规则引擎 `CheckResult`/`check_directory`、stdlib `argparse`/`re`/`json`）：五项检查 `check_annotation`/`check_structure_patterns`/`check_security_patterns`/`check_type_patterns`/`check_error_patterns` 及辅助 `_find_function_end`/`_build_security_patterns`/`_is_valid_security_match`/`_is_valid_type_issue` → `_ai_quality_gate_checks.py`；`check_file`、`_run_check_dispatch`、`_build_file_not_found`、`_determine_checks` 与其消费的 `_ALL_CHECKS`/`_DEFAULT_CHECKS` → `_ai_quality_gate_core.py`（核心与常量真源）；`_parse_args`、`_collect_files`、`_collect_path_files`、`_filter_excluded` 及 `_FILE_EXTENSIONS`/`_SUPPORTED_SUFFIXES` → `_ai_quality_gate_collect.py`；`_run_checks`、`_print_results`、`_compute_result_counts`、`_print_json_results`、`_print_text_results` → `_ai_quality_gate_output.py`。依赖方向单向：checks 与 collect 不依赖门面，core 依赖 checks，output 依赖 core 的分派面，无循环；迁移中仅补导入，不改逻辑；
2. **核心分派走子模块直引（实测无 patch 面）**：`_run_check_dispatch` 原以模块全局直调五项检查。落盘全仓复核结论：无 `patch("tools.scripts.ai_quality_gate.*")` / `setattr(... ai_quality_gate ...)` 模块级 patch（仅 `test_cli_coverage.py` patch `sys.argv` 后导入 `main`，及 `test_quality_gate_file_length.py` 导入 `MAX_FILE_LINES` 原值断言，无人替换常量），故分派直引 checks 子模块函数对象、常量经函数内延迟读取真源模块属性（见决策 6），不引入门面解析层。与 ADR-103 的区别即在于此：patch 面须实测枚举，不得按主路径推断，也不得为不存在的 patch 面预付解析复杂度；
3. **门面保全**：`ai_quality_gate.py` 重写为门面，保留脚本 docstring 与 `_bootstrap` 双路引导块（20-25 行，脚本直跑依赖）、`MAX_FILE_LINES` 转发行（自核心常量再导出，值仍经 `_extract_thresholds({})["max_lines_per_file"]` 单源，不在核心另立第二真源）、五项检查与 `check_file`、子模块函数按域再导出，`__all__` 声明全部再导出符号（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态）；`main` 与 `if __name__ == "__main__": main()` 守卫保留在门面，`domain_checks.py` 与 `hooks_runner.py` 的门面导入零改动。常量单一真源：`_ALL_CHECKS`/`_DEFAULT_CHECKS`/`_FILE_EXTENSIONS`/`_SUPPORTED_SUFFIXES` 各仅一处存于其子模块，门面仅按需再导出内部名 `_ALL_CHECKS` 等供既有导入面（以落盘复核为准），不复制值；
4. **基线不新增**：新代码不进存量（沿 ADR-102 决策 2 口径）；门面与子模块期望五检查全净（结构含行数、类型含 `Any` 字面量、命名、安全、复杂度），落盘后以 `baseline recompute` 复验（待整合复验）；
5. **一次性迁移脚本不入库**：AST/行段切分脚本执行后删除（沿 ADR-103 决策 5），逐字搬移等价性由函数集合核对（原 23 函数 + 5 常量 = 子模块集合）、精确子串计数断言与定向测试三方证明。
6. **常量延迟读取消循环**：五检查与收集两子模块原以顶层值导入消费 core 常量（`MAX_FILE_LINES` 与 `_ALL_CHECKS` 系），与 core 中段导入五检查/收集函数成环，任一入口序下均有一向 ImportError。处置：两子模块删除顶层常量导入，改为函数内 `from tools.scripts import _ai_quality_gate_core as _core` 延迟导入、使用点经 `_core.<常量>` 调用时读取真源属性；core 保留先定义常量再中段导入子模块实现的顺序。常量仍单一真源、值不变（`MAX_FILE_LINES` 300），仅读取形态变化；
7. **原意外再导出面保全**：原门面经 helpers 导入意外再导出 `_is_in_string`/`_process_string_char`，被 `test_enforcement_supplement.py` 依赖。门面补此二符号转发恢复原可达面（不改变 23 函数归属），与 ADR-103「门面保全原命名空间」的口径一致；

## 后果

- ✅ 644 行单文件收敛为门面 + 4 子模块，全部目标 ≤300 行生效阈值；`main` 入口、`MAX_FILE_LINES` 转发与九个引用测试文件的门面导入面零改动；
- ⚠️ 脚本直跑（`python tools/scripts/ai_quality_gate.py`）与 `-m` 双路引导在门面，子模块新增相对导入假设包上下文，须以两路冒烟复验（`_bootstrap` 注释既有约束）；
- ⚠️ `_checks` 子模块恰 300 行贴限（含 AI-GEN 头行），后续任何加行即触发 structure 存量，改五检查逻辑时须同步留意分流；
- ⚠️ 常量改函数内延迟读取（决策 6）：静态检索常量定义仍单源可达，但使用点须经 `_core.` 前缀；
- ⚠️ `_SUPPORTED_SUFFIXES` 由 `_FILE_EXTENSIONS` 推导，两常量必须同模块同改，门面不得复制其一。

## 相关决策

- ADR-103：supply_runner 拆分（门面 `__all__` 形态、patch 面实测枚举教训）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-101：auto_fix 二级拆分（门面保全前例）
- ADR-100：auto_fix 一级拆分（门面解析先例）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）
- ADR-091：门禁阈值单源（`MAX_FILE_LINES` 转发 `_extract_thresholds`）

## 验证

- 定向测试：`test_enforcement.py` + `test_enforcement_supplement.py` + `test_quality_gate_file_length.py` + `test_cli_coverage.py` + `test_governance_auditor_full.py` + `test_zero_coverage_modules.py` + `test_jcode_cli.py` + `test_jcode_cli_round2.py` 与 ADR-104 侧 7 文件合并复跑共 236 passed（主会话整合实测）；
- 函数集合核对：原 23 函数 + 5 常量 = 子模块集合（门面与子模块 `is` 同一对象），`MAX_FILE_LINES` 转发值 300；脚本直跑冒烟 exit 0（`ai_quality_gate.py --file ... --format json`）；三条导入路径冒烟通过（门面 / checks / core 入口均可加载，决策 6 回归）；
- `ruff check` + `ruff format --check` 与 `mypy`（门面 + 4 子模块）：All checks passed / Success（主会话整合实测）；
- `ai_quality_gate.check_file` 五检查：五文件全部 `passed=True` 零 issues（主会话整合实测）；行数门面 157、checks 300、collect 111、output 109、core 178；
- `baseline recompute`：两条 structure 存量已删并复算一致（57 存量 / 46 文件，主会话整合实测；`_ast_walkers.py` 与 `ai_quality_gate.py` 各 1 条，59→57、48→46）；
- 远程 CI：以推送后新 run 结果为准。
