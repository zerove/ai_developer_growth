# ADR-120: ast_fixer 拆分（FixResult/FixReport 与 ASTFixer 留门面、策略域迁子模块、类属性替换面保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/ast_fixer.py`（原 503 行，三类：`FixResult`/`FixReport`/`ASTFixer`）拆为门面与域子模块；门面保留三类对外形态与全部对外符号，修复策略按域迁入同目录子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 503 行版本为准）：三类两层——数据类层 `FixResult`（dataclass，`rule_id`/`description`/`file`/`line`/`column`/`original`/`replacement`/`confidence`/`auto_safe` 九字段）、`FixReport`（dataclass，含 ADR-066 `applied_fixes` 与 ADR-070 `syntax_violation` 三态、`syntax_error`）；引擎层 `ASTFixer`（11 方法：`__init__`、`fix_file`、`_verify_syntax`、`fix_content`、`_fix_bare_except`、`_fix_bare_except_pass`、`_fix_unused_variables`、`_fix_empty_functions`、`_fix_long_functions`、`_apply_fix`、`format_fix_report`），构造经 `get_parser()` 取 `ASTParser`，头部导入 `ast_parser` 三符号与标准库 `ast`/`re`/`time`/`dataclasses`/`Path`/`Any`。

消费面核查（落盘前实测）：

- `_auto_fix_verify`：`tools/scripts/rules_engine/_auto_fix_verify.py:21` 自门面导入 `ASTFixer`，其 `_verify_syntax` 委托 `ASTFixer()._verify_syntax(content, lang)`，为独立写盘路径的语法自检真源；
- `phase_runner` 函数内导入：`tools/scripts/hooks/phase_runner.py:266` 在函数体内 `from tools.scripts.rules_engine.ast_fixer import ASTFixer` 并实例化（272 行），同文件 363 行 docstring 引用 `ASTFixer` 实例类型；
- `fix_engine` 延迟导入：`tools/fix_engine/__init__.py:175` 延迟导入 `ASTFixer` 并调用 `_verify_syntax`（177 行），与 `_auto_fix_verify` 并列为写盘前语法自检路径（ADR-072）；
- 测试直引面：`tests/test_ast_fixer_full.py:17` 导入 `ASTFixer`/`FixReport` 并在用例内多次导入 `FixResult`；`tests/test_ast_fixer_persistence.py:30` 导入 `ASTFixer` 锁定 `fix_file` 落盘与可观测性回归（ADR-066）；另有 `tests/test_write_path_exit_code_acceptance.py:84` 导入 `ASTFixer`/`FixResult` 并以类属性替换 `ASTFixer._fix_empty_functions`（105 行），`tests/test_ast_fixer_write_verification_directory.py:124` 同样替换该类属性——类属性替换面是本文件特有保全点（见决策 2）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件基线含 1 条 `structure` 文件级存量随拆分删除、2 条 `structure` 函数级存量（`ASTFixer` 含 `ASTFixer` 函数级基线 2 条），新代码不进存量，函数级 2 条的删除条件见决策 4 与未决项。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **门面留三类与对外形态**：`ast_fixer.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `FixResult`/`FixReport`/`ASTFixer` 并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。三类字段与方法签名逐字不变；`_auto_fix_verify`、`phase_runner` 函数内导入、`fix_engine` 延迟导入三处源码消费面及测试直引面零改动；
2. **类属性替换面保全（本文件硬约束）**：测试以 `ASTFixer._fix_empty_functions = buggy` 在类对象上替换方法（`test_write_path_exit_code_acceptance.py:105`、`test_ast_fixer_write_verification_directory.py:124`）。拆分后 `ASTFixer` 必须仍是一个可被类属性赋值替换、且替换后经 `fix_content`/`fix_file` 内部调用真实生效的类对象；策略方法若迁子模块，内部调用点须经类/门面当前属性解析（沿 ADR-103/110 通则），不得在子模块内以裸名直调而绕过类属性替换。该面须以定向测试复验，未复验前不得宣称保全（登记未决项 U120-1）；
3. **策略按域逐字迁入子模块**：bare-except 域（`_fix_bare_except`/`_fix_bare_except_pass`）、未用变量域（`_fix_unused_variables`）、空函数域（`_fix_empty_functions`）、长函数域（`_fix_long_functions`）与应用/报告域（`_apply_fix`/`format_fix_report`）按域迁入子模块，方法体逐字不变，仅每子模块头文件按实测全局引用补齐导入；`_verify_syntax` 为 `_auto_fix_verify` 与 `fix_engine` 的共用真源，其归属以不破坏两处调用语义为先，整合时定落点并回填。`ASTFixer` 类本体落点（整类迁子模块经门面再导出，或门面组装）以整合实测为准，本 ADR 不预断（登记未决项 U120-2）；
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 文件级条目，子模块新增存量为零（沿 ADR-102 决策 2）；函数级 2 条存量仅在对应超限方法经拆分后实测不超限时删除，方法体逐字搬移未改变行数时不得强删，结论与逐条对应关系待整合实测回填（登记未决项 U120-3）。一次性迁移脚本执行后删除。

## 后果

- ✅ 503 行单文件收敛为门面加策略子模块，三处源码消费面导入路径逐字不变；
- ⚠️ `ASTFixer._fix_empty_functions` 类属性替换面为静默失效高风险点：策略迁子模块后若内部调用直引子模块全局，错误注入替身将不生效而测试可能假绿，须定向复验（决策 2）；
- ⚠️ 函数级 2 条基线的删除与否取决于大方法实测行数，不得预断（决策 4）；
- ⚠️ `_verify_syntax` 双消费面（`_auto_fix_verify`、`fix_engine`）须在落点确定后逐一复核语义未变。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面解析通则、保全口径先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-066：`fix_file` 落盘与 `applied_fixes` 可观测性
- ADR-070：语法自检拒绝写盘（`syntax_violation` 三态）
- ADR-072：三条写盘路径语法自检

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 66 行、`_ast_fixer_models.py` 57 行（`FixResult`/`FixReport` 整类）、`_ast_fixer_core.py` 263 行（`_FixCoreMixin`：`fix_file`/`fix_content`/`_verify_syntax`/`_apply_fix`/`format_fix_report`）、`_ast_fixer_strategies.py` 162 行（`_FixStrategiesMixin`：`__init__` 与五个 `_fix_*` 策略）、`_ast_fixer_resolver.py` 48 行、`_ast_fixer_unused.py` 46 行、`_ast_fixer_empty.py` 52 行，全部 ≤300 行。方法体逐字搬移，11 方法以两 mixin 组合完整在场且三类 ``__module__`` 均为门面；类属性替换面（``ASTFixer._fix_empty_functions`` 两处用例）经 ``_resolve_method`` 从门面类取当前属性再绑定实例，定向测试真实生效。`test_ast_fixer*` 与 `test_write_path_exit_code_acceptance` 合计 92 passed；`ruff check`/`format --check`/`mypy` 与结构检查全绿。
- 附带处置（协调者）：结构检查口径（函数 >50 行）对拆分后函数级存量 2 条的归属实测——原超限函数 ``fix_file``（101 行，签名多行展开）落 ``_ast_fixer_core`` 后计数器实测零命中：其行段扫描自 ``def`` 后一行起算且遇同级缩进即止，多行签名下该段实测不构成超限条目（整合复算一致，基线行）；``_fix_unused_variables`` 51 行与 ``_fix_empty_functions`` 63 行在策略文件内命中，经下述抽取消解。经内部抽取消解：未使用变量扫描循环落 `_ast_fixer_unused._find_unused_assignments`、空函数扫描落 `_ast_fixer_empty._scan_empty_functions`（判定逐字对应，方法本体保留 docstring 与调用），两方法实测均 ≤50 行；基线 ``ast_fixer.py`` 两条结构存量随之删除，解析器 ``Any`` 两处以 `type:使用 Any 类型` 2 条入基线（ADR-103 解析器模式通例，与既有 chaos/docker 解析器同形态）。
- 基线：本文件 1 条文件级加 2 条函数级 `structure` 存量已随拆分删除；全波基线 44 条/33 文件 → 41 条/31 文件（净删 3 条删除口径外加 2 条解析器 Any 入账，`baseline recompute` 与现状一致）
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：U120-1 类属性替换面经 ``_resolve_method`` 复验通过（关）；U120-2 类本体落点为门面组合类（继承核心混入），``_verify_syntax`` 落 `_ast_fixer_core`（关）；U120-3 函数级 2 条经内部抽取实测不超限后删除，逐条对应见上（关）；U120-4 行数与归属已实测回填（关）。四项全关，终裁以远程 CI 为准。
