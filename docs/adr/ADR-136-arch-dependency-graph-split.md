# ADR-136: arch/dependency_graph 拆分（3 类 17 定义按模型/图构建/导入解析/分析切分、无字符串 patch 面、经 .arch 导入保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/arch/dependency_graph.py`（原 390 行）拆为门面与域子模块；门面保留 `DependencyIssue`/`ArchitectureSettings`/`DependencyGraph` 三类对外形态；既有 `tools/scripts/rules_engine/arch/_dependency_graph_helpers.py` 零触碰。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 390 行版本为准）：三类共 17 个定义——`DependencyIssue`（`to_issue` 1 方法）、`ArchitectureSettings`（`from_yaml` 1 方法）、`DependencyGraph`（14 方法：`__init__`、`analyze_directory`、`_build_graph`、`_build_module_index`、`_collect_code_files`、`_extract_imports_in_file`、`_iter_imports`、`_resolve_import`、`_import_candidates`、`_find_cycles`（含嵌套 `dfs`）、`_find_hubs`、`_detect_lang`、`module_count`、`edge_count`）。头部自 `._dependency_graph_helpers` 分四组导入辅助符号，自 `..models` 导入 `Issue`。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：全仓无对 `dependency_graph` 的字符串 patch 面，拆分后无需经门面属性解析的被替换名，替身面风险低；消费一律经导入面到达——`rules_engine/_checker_arch.py:19` 经 `.arch` 包导入 `DependencyGraph`（另 `:26` 导入 `LayerConfig`），`arch/layer_checker.py:19` 自 `.dependency_graph` 直导 `DependencyGraph`/`DependencyIssue`，`arch/__init__.py:11` 再导出 `DependencyGraph`/`DependencyIssue`；三类在拆分后须仍自门面模块可导入、同一类对象，`layer_checker` 与 `_checker_arch` 导入零改动；
- 域划分（以拆分前类体为准）：模型域（`DependencyIssue`/`ArchitectureSettings`）、图构建域（`DependencyGraph.__init__`/`_build_graph`/`_build_module_index`/`_collect_code_files`）、导入解析域（`_extract_imports_in_file`/`_iter_imports`/`_resolve_import`/`_import_candidates`/`_detect_lang`）、分析域（`analyze_directory`/`_find_cycles`/`_find_hubs`/`module_count`/`edge_count`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量（文件超过 N 行 1 条）随拆分删除。

窗口前提（本窗六拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前波六、波七 ADR-128~135 已收敛 8 文件、基线降至 37/25，本波为清存量最后六个超 300 行文件之一。

## 决策

1. **门面留三类对外形态**：`dependency_graph.py` 重写为门面，保留原 docstring 要旨（import 解析到真实模块的架构守卫修复说明），自子模块显式再导出三类并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。三类字段与方法签名逐字不变，经 `.arch` 与 `layer_checker` 的既有导入面零改动；
2. **既有 `_dependency_graph_helpers.py` 零触碰（本文件硬约束）**：四组辅助符号真源、文件内容与被导入路径全部不变；拆分后子模块继续自该真源导入，禁止把其逻辑复制进新子模块另成双真源；
3. **按域逐字迁入子模块**：模型域、图构建域、导入解析域、分析域按域逐字迁入子模块，方法体零改动（`_find_cycles` 的嵌套 `dfs` 随其宿主方法同行迁移），仅每子模块头文件按实测全局引用补齐导入；`DependencyGraph` 整类落点（整类迁子模块经门面再导出，或按域分居组装）以整合实测为准，本 ADR 不预断（登记未决项 U136-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（三类及 17 定义等于门面与子模块集合）与定向测试证明（登记未决项 U136-2）。

## 后果

- ✅ 390 行单文件收敛为门面加域子模块，`_checker_arch`/`layer_checker`/`.arch` 包三处消费面零改动；
- ⚠️ 无字符串 patch 面降低替身面风险，但三类若门面与子模块各存一份将致 `isinstance`/同一性断裂，须同一对象复验（决策 1）；
- ⚠️ 导入解析口径（模块路径索引、树外依赖不建边）为本文件核心语义，逐字搬移中任何改写都将使循环依赖检测静默假绿，须全量定向复验；
- ⚠️ `_find_cycles` 含嵌套 `dfs` 与三态结果，跨域拆分时须整段同行，禁止拆散递归状态。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-127：semantic_checker 拆分（多类分域、既有子模块零触碰、私有面保全先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（390 行，三类 17 定义）：
  - 门面 `tools/scripts/rules_engine/arch/dependency_graph.py` 50 行，零函数体，显式再导出三类，`__all__` 声明再导出意图；
  - `_arch_dep_graph_models.py` 110 行：`DependencyIssue`、`ArchitectureSettings`；
  - `_arch_dep_graph_graph.py` 256 行：`DependencyGraph` 整类（14 方法含嵌套 `dfs`），整类落点即 U136-1 裁定，禁止在门面与子模块各存一份；
  - HEAD 符号集合核对：拆分前 3 类零缺失；既有 `_dependency_graph_helpers.py` 四组导入路径不变，`git diff` 为空；
- 替身面复核（U136-2 关闭）：全仓无对 `dependency_graph` 的字符串 patch，消费经导入面到达。活体同一性：门面 `DependencyGraph`/`DependencyIssue` 与 `.arch` 包、`layer_checker` 导入为同一对象，三类 `__module__` 均保留门面模块名；
- 计划命令复跑（U136-3 关闭）：门面加子模块 `ruff format` 先行，两次复跑 `ruff check`、`ruff format --check`、`mypy` 均零问题；定向 `tests/test_arch_layer_round.py` 与 `tests/test_dependency_graph_resolution.py` 计入六文件族联合复验 190 例全绿；
- 基线（U136-4 关闭）：`tools/scripts/rules_engine/arch/dependency_graph.py` 的 `structure:文件超过 N 行` 1 条随拆分删除，无新登记，子模块新增存量为零；全波基线 37/25 降至 30/19（基线文件 7 条 structure 条目删除：本文件、release、rule_author、rule_registry×2、checker、audit_to_pr，零新增）；
- `python -m` 与直跑入口在测试面覆盖（无 `__main__` 的库模块以导入与定向测试为准）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：U136-1 至 U136-4 全部关闭（非阻塞）。
