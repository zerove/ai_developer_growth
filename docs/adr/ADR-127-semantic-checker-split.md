# ADR-127: semantic_checker 拆分（四类按图/结果/检查器切分、既有 import_checks 零触碰、public_api 消费面保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/semantic_checker.py`（原 463 行，四类：`ImportGraph`/`ComplexityMetrics`/`SemanticResult`/`SemanticChecker`）拆为门面与域子模块；既有 `tools/scripts/rules_engine/_semantic_import_checks.py`（60 行）零触碰；门面保留四类对外形态。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 463 行版本为准）：四类——`ImportGraph`（35 行，3 方法：`add_edge`/`find_cycles`/`find_unused_imports`）、`ComplexityMetrics`（97 行，dataclass）、`SemanticResult`（115 行，dataclass）；`SemanticChecker`（126 行，12 方法：`__init__`（经 `get_parser()` 取解析器）、`analyze_file`、`analyze_directory`、`_parse_single_file`、`_emit_import_cycle_issues`、`_collect_source_files`、`_check_complexity`、`_check_missing_docstrings`、`_calculate_metrics`、`_accumulate_function_metrics`、`_accumulate_class_metrics`、`_compute_averages`）。头部自 `_semantic_import_checks`（21 行）导入 `SemanticIssue`/`_check_from_import`/`_check_module_import`，自 `ast_parser`（26 行）导入四符号。

消费面核查（落盘前实测）：

- 九测试文件消费面：`tests/test_semantic_checker.py`、`tests/test_semantic_checker_pure.py`、`tests/test_semantic_checker_deep.py`、`tests/test_semantic_checker_private.py`、`tests/test_semantic_checker_public_api.py`、`tests/test_semantic_checker_public_api_directory.py`、`tests/test_semantic_checker_total_lines.py`、`tests/test_semantic_rules_integration.py`（函数内导入 `SemanticChecker`，138/149 行）、`tests/test_ast_parser_monster.py:10` 共九个文件自门面导入四类子集（`test_semantic_checker_private.py` 直调 `_accumulate_*` 私有面、`test_semantic_checker_pure.py` 直调 import 检查面）；拆分后九文件导入面与私有方法可达性必须逐字不变；
- 既有 `_semantic_import_checks` 零触碰（硬约束）：三符号真源、文件内容、被导入路径全部不变；其函数由 `SemanticChecker` 检查路径消费，拆分后子模块继续自该真源导入，门面再导出 `SemanticIssue` 等符号时以整合实测清单为准（登记未决项 U127-1）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除，新代码不进存量（逐条对应待整合实测回填）。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **门面留四类对外形态**：`semantic_checker.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `ImportGraph`/`ComplexityMetrics`/`SemanticResult`/`SemanticChecker`（及经整合实测确认的再导出符号）并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。四类字段与方法签名逐字不变，九测试文件导入零改动；
2. **既有 `_semantic_import_checks.py` 零触碰（本文件硬约束）**：三符号真源与导入路径不变；`SemanticChecker` 检查路径继续经该真源调用 `_check_from_import`/`_check_module_import`，不得复制其逻辑至新子模块；
3. **按域逐字迁入子模块**：图域（`ImportGraph`）、模型域（`ComplexityMetrics`/`SemanticResult`）、检查器域（`SemanticChecker` 十二方法，含文件/目录分析与指标累积簇）按域逐字迁入子模块，方法体零改动，仅每子模块头文件按实测全局引用补齐导入；`SemanticChecker` 整类落点（整类迁子模块经门面再导出，或门面组合类）以整合实测为准，本 ADR 不预断（登记未决项 U127-2）；
4. **私有面可达性保全**：`test_semantic_checker_private.py` 直调的 `_accumulate_function_metrics`/`_accumulate_class_metrics` 等私有方法须在拆分后仍经门面类同一对象可达，方法归属子模块不得改变其绑定语义；
5. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原四类及 `ImportGraph` 3 方法、`SemanticChecker` 12 方法等于门面与子模块集合）与定向测试证明。

## 后果

- ✅ 463 行单文件收敛为门面加域子模块，九测试文件消费面与既有 import 检查子模块零改动；
- ⚠️ `SemanticChecker` 十二方法含私有累积面：整类迁移落点错误将致九文件导入或私有直调断链，须全文件复验（决策 1/4）；
- ⚠️ `_semantic_import_checks` 三符号若被误复制至新子模块将生双真源漂移，须单源定点（决策 2）；
- ⚠️ `test_ast_parser_monster.py` 与 `test_semantic_rules_integration.py` 为跨模块消费面，易在只跑同名文件时漏检，计划清单须全列。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-123：secret_scanner 拆分（既有 helpers 零触碰与回引保全先例）

## 验证

- 整合实测（行数）：原 463 行 → 门面 `semantic_checker.py` 91 行 + `_semantic_checker_models` 115 行 + `_semantic_checker_scan` 227 行 + `_semantic_checker_checks` 92 行 + `_semantic_checker_metrics` 100 行 + `_semantic_checker_resolver` 48 行，全部在 300 行上限内，四类集合与方法集合等价（ImportGraph 3 法、SemanticChecker 12 法）；
- 计划命令复跑：`ruff check` 与 `ruff format --check`（新六文件集）全绿，`mypy semantic_checker.py` 成功无问题，定向测试十文件（含九消费面加 degraded_visibility）合计 106 passed；
- 替身面结论：全仓无对 `SemanticChecker` 类方法或门面名的类级替换，实例级三处随实例查找天然生效；结构性跨域三调用点（`_check_complexity`/`_check_missing_docstrings`/`_calculate_metrics`）经 `_semantic_checker_resolver._resolve_method` 从门面类解析，自测类级替换已验证到达真实路径；既有 `_semantic_import_checks.py` 零触碰（`git diff` 为空），四类 `__module__` 皆为门面；
- 结构检查：`check_structure_patterns` 对门面与五子模块零命中，本文件结构存量 1 条随拆分删除；解析器 `type:使用 Any 类型` 2 条经 `hooks_runner baseline recompute` 实测入基线（ADR-103 解析器通例）；`vars(SemanticChecker)` 不直接包含混入方法，枚举须经 `__mro__` 收集，与 ast_fixer 先例同构；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U127-1 门面再导出全集以本节为准；U127-2 三混入组合类落门面定界闭合；U127-3 私有面同一性经十文件复验确认；U127-4 行数与基线对应关系以本节回填闭合。
