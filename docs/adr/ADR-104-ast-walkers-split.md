# ADR-104: _ast_walkers 巨型拆分（三类 walkers 按域迁入子模块、门面再导出保 ast_parser 导入面）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/rules_engine/_ast_walkers.py`（828 行）拆为三个同目录子模块与门面内两个组合类：`_ast_walkers_imports.py`（`_ImportWalkers`，235 行）、`_ast_walkers_functions.py`（`_FunctionWalkersFront` 前半 7 方法，228 行）、`_ast_walkers_classes.py`（`_ClassWalkersBase` 后更名类体，252 行）；门面 246 行再导出并组合 `_FunctionWalkers/_ClassWalkers`（函数域单类 353 行超 300 阈值，组合形态见决策 4）

## 背景

`_ast_walkers.py` 828 行、42 个符号（3 个 mixin 类 + 39 个方法），是 ADR-014 渐进拆时从 `ast_parser.py` 抽出的按语言分组私有方法集合，三类成明确继承链：`_ImportWalkers`（29-245 行，基类，含 import/globals/error 提取与 `_get_text`/`_count_nodes`/`_detect_language` 等通用工具共 15 方法）← `_FunctionWalkers(_ImportWalkers)`（246-600 行，含类属性 `_REGISTRY_DELEGATED_LANGUAGES` 与 13 方法）← `_ClassWalkers(_FunctionWalkers)`（601-828 行，11 方法）。模块仅依赖 `ast_nodes` 数据层（`ASTNode`/`ClassInfo`/`FunctionInfo`/`ImportInfo`/`_TreeNode`）、`._ast_utils` 工具函数与 `_common.detect_language`，不依赖 `ast_parser` 门面自身（模块头 docstring 明示），无模块级常量（类外常量为零）。

拆分面核查（落盘前实测）：

- 测试直引为零：`agentgrep` 于 `tests/**/*.py` 检索 `_ast_walkers`，命中 0 文件、0 处，即无任何测试以 `from ..._ast_walkers import ...` 或 `patch.object` 方式绑定本模块；
- 唯一源码消费方为 `tools/scripts/rules_engine/ast_parser.py`：其 27-29 行以 `from ._ast_walkers import _ClassWalkers/_FunctionWalkers/_ImportWalkers` 显式再导出三类，并于 103 行组合 `class ASTParser(_ClassWalkers, _FunctionWalkers, _ImportWalkers)`。拆分后该导入面必须逐字不变；
- 间接覆盖面为以 `ASTParser` 为入口的测试族（grep `ast_parser|ASTParser` 于 `tests/**/*.py` 命中逾百文件，含 `test_ast_parser.py`、`test_ast_parser_monster.py`、`test_ast_parser_lru.py`、`test_ast_parser_recursion.py`、`test_ast_parser_partial_install.py`、`test_ast_parser_import_fix.py`、`tests/unit/test_parser_python.py` 等），子模块化只搬运方法体、类与继承链不变时其行为不变，但仍须经定向测试复验（见验证）。

另查明行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），500 行口径（`max_file_length`）从未接线，本次逐文件目标 ≤300 行、代码评审目标 ≤285 行（含头文件余量）。门面保全 patch 面、`__all__` 声明意图而不用 `noqa` 豁免 F401 的形态，沿 ADR-099/100/101/103 先例。

## 决策

1. **三域逐字搬移**：按原类分界逐字迁入同目录子模块，方法体、docstring、类属性零改动，仅每模块头文件按实测全局引用补齐导入（`_ast_walkers_imports` 承原头部的 `_ast_utils` 8 函数、`ast_nodes` 5 符号、`_common_detect_language`、`Path`、`Any`；`_ast_walkers_functions` 额外承类属性 `_REGISTRY_DELEGATED_LANGUAGES` 原样与其引用的 `FunctionInfo`/`ClassInfo`/`_TreeNode`；`_ast_walkers_classes` 同理承其引用符号）：`_ImportWalkers` 及其 15 方法 → `_ast_walkers_imports.py`；`_FunctionWalkers` 及其类属性与 13 方法 → `_ast_walkers_functions.py`；`_ClassWalkers` 及其 11 方法 → `_ast_walkers_classes.py`；
2. **继承链与跨类互调保全**：三子模块保持 `_FunctionWalkers(_ImportWalkers)`（自 `_ast_walkers_imports` 导入基类）、`_ClassWalkers(_FunctionWalkers)`（自 `_ast_walkers_functions` 导入基类）的单向继承链，无循环导入；方法间经 `self.` 的跨类互调（如 `_ClassWalkers._extract_classes` 调 `self._registry_parse`、函数域与类域共用 `_get_text`/`_count_nodes`）依赖组合类 `ASTParser` 的完整 MRO，搬移不改 `self` 语义，无需门面解析器（与 supply_runner 的 patch 面陷阱不同：本模块无测试 patch 面、无模块级自由函数分发）；
3. **门面再导出**：`_ast_walkers.py` 重写为门面，保留原 docstring 要旨并追加 ADR-104 说明，自三子模块显式导入三类并以 `__all__ = ["_ImportWalkers", "_FunctionWalkers", "_ClassWalkers"]` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/100/103 门面形态）；`ast_parser.py` 27-29 行的导入语句与 `ASTParser` 基类序零改动。常量单一真源：本模块无模块级常量，类属性 `_REGISTRY_DELEGATED_LANGUAGES` 仅存于 `_ast_walkers_functions` 一处，门面不复制；
4. **函数域超限消解（组合形态）**：按原类分界实测函数域 246-600 行约 355 行，整类入一文件超 300 行阈值，与 ≤300 目标冲突。落盘裁决：函数域按方法原序拆两混入——前半 7 法（`_registry_parse`、`_extract_functions`、`_walk_functions`、`_walk_python_functions`、`_parse_python_function`、`_walk_js_functions`、`_parse_js_function`）保留于 `_ast_walkers_functions.py` 的 `_FunctionWalkersFront(_ImportWalkers)`；后半 6 法（Rust/Go/通用系）定义于门面 `_FunctionWalkersPart2`；门面组合类 `_FunctionWalkers(_FunctionWalkersFront, _FunctionWalkersPart2)` 为对外唯一函数域类名。类域同法：子模块 `_ClassWalkers(_FunctionWalkersFront)` 类体保留在 `_ast_walkers_classes.py` 第 19 行（类名在子模块内仍为 `_ClassWalkers`，门面以 `_ClassWalkersBase` 别名导入该同一类对象），门面 `_ClassWalkers(_ClassWalkersBase, _FunctionWalkersPart2)` 组合补齐后半 6 法。方法体逐字、类内顺序不变；`self.` 跨半互调在组合后 MRO 可达，两混入各带 `TYPE_CHECKING` 类型声明块（运行期无属性、不遮蔽真实实现）供静态自调用识别。`_ast_walkers_functions` 最终 228 行、门面 246 行，均 ≤300，无新增基线存量（沿 ADR-102 决策 2 口径）；组合类 `__name__` 仍为 `_FunctionWalkers/_ClassWalkers`，`ast_parser` 只从门面取类，不受子模块非同一对象影响；
5. **一次性迁移脚本不入库**：AST/行段切分脚本执行后删除（沿 ADR-103 决策 5），逐字搬移等价性由方法集合核对（原 39 方法 + 3 类 = 子模块集合）与定向测试证明。

## 后果

- ✅ 828 行单文件收敛为门面 + 3 域子模块，`ast_parser` 导入面与 `ASTParser` 组合类零改动；
- ⚠️ 函数域与类域各出现「子模块基名类 + 门面组合类」双对象（组合类直接继承子模块类，含全部方法），直接从子模块导入 `_ClassWalkers` 者将缺后半 6 法；`ast_parser` 只从门面取类，当前无其他消费方，新增消费须从门面导入（决策 4）；
- ⚠️ 三子模块需各自补齐头文件的 `_ast_utils`/`ast_nodes` 导入，漏补一个符号到运行期才暴露，须以导入冒烟与定向测试覆盖；
- ⚠️ 继承链跨文件后，IDE/静态检索的类定义跳转多一层间接，门面再导出是唯一聚合点。

## 相关决策

- ADR-103：supply_runner 拆分（门面 `__all__` 形态、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-101：auto_fix 二级拆分（门面保全前例）
- ADR-100：auto_fix 一级拆分（patch 面先例，本模块无 patch 面故不需解析器）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）

## 验证

- 定向测试：`test_ast_parser.py` + `test_ast_parser_monster.py` + `test_ast_parser_lru.py` + `test_ast_parser_recursion.py` + `test_ast_parser_partial_install.py` + `test_ast_parser_import_fix.py` + `tests/unit/test_parser_python.py`（与 enforcement 侧 156 项合并复跑共 236 passed，主会话整合实测）；
- 方法集合核对：原 39 方法 + 3 类 = 子模块与组合类集合（函数域 13 法全在门面 `_FunctionWalkers`，类属性 `_REGISTRY_DELEGATED_LANGUAGES` 仍仅存 Front 一处）；`ASTParser` 三基类与门面同一对象、pickle 三类回路自洽；
- `ruff check` + `ruff format --check` 与 `mypy`（门面 + 3 子模块）：All checks passed / Success（主会话整合实测）；
- `ai_quality_gate.check_file` 五检查与行数：门面 246、imports 235、functions 228、classes 252 行，全部 ≤300 且五检查 `passed=True`（主会话整合实测）；
- `baseline recompute`：原文件 structure 条目随 828→246 行删除（与 ADR-105 同批，整合后一致性见 ADR-105 验证节）；
- 远程 CI：以推送后新 run 结果为准。
