# ADR-115: validators/cli 拆分（build_parser 整函数迁子模块、引用形态不变、main 输出语义保全）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/rules_engine/validators/cli.py`（525 行，19 个顶层函数）拆为门面与按域子模块；`build_parser`（124 行）按优化计划口径整函数迁入独居子模块，校验收集域、自动修复域与输出处理域按域迁入；门面保留 `main` 分发与 `pipeline` 的 from-import 绑定形态。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`validators/cli.py` 525 行，19 个顶层函数：`_get_supported_files`、`print_results`、`build_parser`（58-181 行，124 行，模板数据型长函数）、校验域（`_validate_changed_files`/`_validate_single_file`/`_validate_directory`/`_validate_incremental`/`_validate_full`/`_collect_results`）、修复与阈值域（`_apply_auto_fix`/`_check_thresholds`/`_load_custom_rules`）、输出处理域（`_handle_auto_fix`/`_handle_health_score`/`_handle_linters`/`_handle_output`/`_emit_non_text_output`/`_handle_text_output`）、`main`（482-525 行，44 行）。模块头以 `from .pipeline import detect_language_from_file, validate_directory, validate_file` 三绑定（27 行）、`from ._cli_output import _print_json_results, _print_text_results`、`.health.calculate_health_score`、`.models` 两符号取用依赖，另以别名导入 `_common` 三函数（`file_hash_full as _file_hash`、`load_cache as _load_cache`、`save_cache as _save_cache`）供门面再导出面使用。

消费面核查（落盘前实测，与主会话初步结论一致并补全）：

- `tests/test_validators_cli.py:10-18` 自门面导入 `_file_hash`/`_get_supported_files`/`_load_cache`/`_save_cache`/`build_parser`/`main`/`print_results` 七符号（文件头注 46 测口径，本 ADR 起草时 `rg -c "def test_"` 实测 39 个测试方法，含参数化展开与类内计数口径差异以整合复验为准），大量驱动 `main` 与 `build_parser`；
- `tests/test_write_path_fallback_contracts2.py:114` 自门面导入 `_apply_auto_fix`/`_handle_auto_fix` 锁定返回值契约（空结果 `dry_run` 不得返回 `-1`、须返回 `None` 表示继续），类 docstring 明示「无 fix 不跳过输出」语义：`main` 中 `_handle_auto_fix` 仅在传 `--fix` 时尝试写盘（502-511 行显式 gating 注释，ADR-072 配套修复），非 None 返回才提前 return，输出阶段不得被跳过；
- 源码消费方为 `tools/scripts/validate_language_rules.py:171/267`，两处均以函数内 `from tools.scripts.rules_engine.validators.cli import print_results as _print` / `main as _main` 的 from-import 绑定取用（延迟导入形态），同文件另有 `_merge_rules` 自 `validators.pipeline` 取用的 from-import 形态作参照；
- 本文件对 `pipeline` 的引用形态为模块头 from-import 绑定（`detect_language_from_file`/`validate_directory`/`validate_file` 三名在文件内共 7 处裸名调用），拆分时该绑定落点与形态须逐字保全，不顺带改引用方式（详见决策 3）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`，含末行换行口径亦超），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除（基线总量以整合时实测为准，本 ADR 不锁总量数字），新代码不进存量。

## 决策

1. **`build_parser` 整函数迁入独居子模块（不拆）**：`build_parser` 124 行为参数定义模板数据型长函数，按优化计划「不拆模板长函数」口径整函数迁入独居子模块，函数体、帮助文本与默认值逐字不变，仅头文件补齐 `argparse` 等导入；门面再导出 `build_parser` 供测试直调，`main` 内调用门面名解析（若本体迁子模块而 `main` 留门面，须经门面再导出名取用，不得在门面另行直引子模块实现绕过再导出面）；
2. **校验、修复与输出三域逐字迁入子模块**：校验收集域六函数、修复与阈值域三函数、输出处理域六函数按域迁入同目录子模块，函数体逐字不变，仅每子模块头文件按实测全局引用补齐导入；域间互调（如 `_collect_results` 调 `_validate_*`、`main` 调 `_handle_*`）经门面再导出名取用，`_apply_auto_fix`/`_handle_auto_fix` 返回值契约与 `main` 的 gating 顺序（`_handle_auto_fix` → `_handle_health_score` → `_handle_linters` → `_handle_output` → `_handle_text_output`）逐字保全；
3. **引用形态不变（`pipeline` from-import 绑定逐字保全）**：本文件对 `.pipeline` 三名（`detect_language_from_file`/`validate_directory`/`validate_file`）的模块头 from-import 绑定形态原样保留，迁入子模块时绑定落于子模块头或门面头以落盘实测为准，但形态不得改作模块属性取用或函数内导入，不顺带改引用方式；`validate_language_rules.py` 两处函数内 from-import 绑定零改动；`_common` 三别名导入与 `_file_hash`/`_load_cache`/`_save_cache` 再导出面随门面保留；
4. **门面 `__all__` 形态**：门面 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态），须覆盖 19 函数门面可达面与三 `_common` 别名；门面保留 `main` 分发本体或仅作再导出薄层，以落盘裁决为准，但 `main` 对外签名 `() -> int` 与可调性不变；
5. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 19 函数 = 门面与子模块集合、`build_parser` 参数面不变）与定向测试证明（沿 ADR-103 决策 5）。

## 后果

- ✅ 525 行单文件收敛为门面 + 域子模块，`validate_language_rules` 的委托面与 `main` 输出语义零改动；
- ⚠️ 引用形态为本波次专项风险面：`pipeline` 三名 from-import 绑定若在迁移中改作属性取用，测试对绑定名的 patch 面将漂移，须逐处复核裸名调用点（决策 3）；
- ⚠️ `build_parser` 独居子模块后参数面须逐字核对，帮助文本或默认值漂移只在 CLI 层暴露，须以 `build_parser` 直调测试覆盖（决策 1）；
- ⚠️ 「无 fix 不跳过输出」语义由返回值契约测试锁定，输出处理域迁移时顺序或 None 语义漂移将静默吞输出，须经 contracts2 定向测试复验（决策 2）。

## 相关决策

- ADR-103：supply_runner 拆分（门面 `__all__` 形态、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）
- ADR-072：--fix 显式 gating（`main` 内传参才写盘的既有裁决，本 ADR 保全其形态）

## 验证

- 整合复验通过。命令：`python -m pytest tests/test_validators_cli.py tests/test_write_path_fallback_contracts2.py tests/test_rule_engine_facade.py -q`；三文件 60 passed（车道工报告，主会话集成批复跑一致），`main` 驱动冒烟（存在路径 rc 0、缺失路径 rc 1）。
- 引用形态关闭（原决策 3）：全仓无 `patch("...validators.cli.*")` 替身面，门面侧仅 `test_rule_engine_facade` 替 `validators.pipeline.validate_file/validate_directory`；原 `from .pipeline import detect_language_from_file/validate_directory/validate_file` 绑定形态在 `_cli_validate.py` 逐字保留、不经门面解析（与「绑定不达门面」实测一致，而非改形态绕行）。`build_parser` 与 HEAD 的 `ast.dump` 全等（整函数独占一文件、不拆函数体，沿优化计划模板长函数不拆口径）。补遗：`tests/test_write_path_fallback_contracts.py::test_args_fix_is_actually_read` 旧口径只扫门面文件数 `args.fix` 引用，拆分后读取点在 `_cli_entry`（132 行 `args.dry_run or not args.fix`）恒为 0，远程主 CI 三版本一致红；扫描面随真源迁至门面+`_cli_entry` 双文件（口径与断言不变，测试内留 ADR-115 注释）后转绿。
- 符号集合核对：原 19 函数按域归属（parser/validate/fix/entry），门面 `__all__` 34 符号与子模块逐一 `is` 同一，无缺失。既有子模块 `_cli_output.py`（62 行）为先前拆分遗留文件，本波未动、继续被门面与 `_cli_entry` 共引。
- `ruff check` + `ruff format --check` + `mypy` 五文件全绿（主会话独立复核）。
- `ai_quality_gate.check_file` 五检查五文件全过、0 issues；行数实测：门面 88、`_cli_parser` 132、`_cli_validate` 189、`_cli_fix` 72、`_cli_entry` 148（全 ≤300）。
- 基线节（六拆统一）：`quality-gate --full` 删六条 structure 条目（本波三文件合计 3 条：`_sc_sbom.py`、`rules_engine/dashboard.py`、`rules_engine/validators/cli.py`，加第一波三条），基线 54 issues/43 文件 → 48/37，零新存量；`arch/dependency_graph.py` 条目原样保留（ADR-112）。
- 远程 CI 以推送后新 run 结果为准。
