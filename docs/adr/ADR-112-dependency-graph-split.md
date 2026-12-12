# ADR-112: dependency_graph 拆分（DependencyGraph 按方法域切混入、组合类留门面保全名、四小类迁 models）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/dependency_graph.py`（拆分前 581 行）拆为门面（91 行）与五个同目录子模块：`_dependency_graph_models.py`（60 行，`DependencyNode`/`CircularDependency`/`DependencyConflict`/`ImpactAnalysis` 四小类）、`_dependency_graph_build.py`（130 行，建图混入）、`_dependency_graph_detect.py`（176 行，Tarjan SCC 与冲突检测混入，含 `_tarjan_scc`/`_strongconnect` 两自由函数）、`_dependency_graph_query.py`（143 行，传递查询与影响分析混入）、`_dependency_graph_export.py`（110 行，树/GV/Mermaid/JSON 输出混入）；门面组合类 `DependencyGraph` 继承四混入并保 `__module__ == "tools.scripts.dependency_graph"`。落盘行数以主会话整合复验回填为准，本 ADR 记落盘时状态

## 背景

本 ADR 起草时 AST 复核（以拆分前 581 行版本为准）：顶层 8 符号——四数据类（`DependencyNode` 35-45 行、`CircularDependency` 49-54 行、`DependencyConflict` 58-63 行、`ImpactAnalysis` 67-75 行，均 dataclass、无方法）、单类 `DependencyGraph`（78-490 行，413 行，25 方法）、两自由函数（`_tarjan_scc` 493-513 行、`_strongconnect` 516-561 行）与便捷函数 `analyze_dependency_graph`（564-581 行）。25 方法按域成簇：建图（`__init__`/`build_from_sbom`/`_add_sbom_relationships`/`build_from_dependencies`/`_add_node_if_missing`/`_process_transitive_dependencies`/`_node_key`/`_add_edge`，8 法）、检测（`detect_circular_dependencies`/`_run_tarjan_scc`/`_convert_cycles_to_result`/`detect_conflicts`/`_group_by_name_and_version`/`_convert_groups_to_conflicts`，6 法）、查询（`get_transitive_dependencies`/`get_transitive_dependents`/`analyze_impact`/`_find_critical_path`/`_bfs_to_target`，5 法）、输出（`get_dependency_tree`/`export_graphviz`/`_render_graphviz_nodes`/`_render_graphviz_edges`/`export_mermaid`/`to_json`，6 法）。模块依赖 `supply_chain.SBOM`/`Dependency` 两符号（29 行中段导入 `noqa: E402`）与标准库六符号。单类 413 行超 300 行生效阈值为唯一超限对象，按方法域切混入为唯一可行形态（沿 ADR-104 决策 4 与 ADR-107 先例）。

消费面核查（落盘前实测，与主会话初步结论一致）：

- 源码消费方一处：`tools/scripts/hooks/misc_runner.py:18-22` 自门面导入 `CircularDependency`/`DependencyGraph`/`analyze_dependency_graph` 等符号，dep-graph 五处理器（`_dep_graph_build`/`_analyze`/`_circular`/`_conflicts`/`_impact`/`_export`）以门面类为类型与构造源；
- 测试直引两文件：`tests/test_dependency_graph.py:7-11` 导入 `DependencyGraph`/`DependencyNode`/`analyze_dependency_graph`；`tests/test_misc_runner_round2.py:23` 导入四类（`CircularDependency`/`DependencyConflict`/`DependencyGraph`/`ImpactAnalysis`），并以 `MagicMock(spec=DependencyGraph)` 与 `patch.object(mr, "analyze_dependency_graph", ...)` 替换 misc_runner 侧绑定（门面类对象同一性为 spec 依据）；
- 同名异物排查（落盘前实测）：`tools/scripts/rules_engine/arch/dependency_graph.py`（390 行）为另一独立实现——自带 `DependencyIssue` 与 `ArchitectureSettings` 两类及 `DependencyGraph`（154-390 行，14 方法）面向源码目录的模块级依赖分析，与本文件（面向 SBOM 的包依赖图）仅类名相同、语义与依赖面完全不同。其消费方为架构层自身：`rules_engine/arch/__init__.py:11` 与 `arch/layer_checker.py:19` 经相对导入取类，`tests/test_arch_layer_round.py:13/223` 与 `tests/test_dependency_graph_resolution.py:27` 直引 arch 版。基线四条 `structure` 存量中二者各居其一（本文件 1 条 + arch 版 1 条），须在复算时分开对账，不得混计；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除（arch 版条目不在本 ADR 范围）。

## 决策

1. **四小类迁 models，单类按域切四混入**：四 dataclass 整类迁入 `_dependency_graph_models.py`（逐字不变，`__module__` 随之变为子模块全名；该四类仅作字段容器，消费方经门面取类、不依赖其全名文本——同 ADR-107 决策 2 对 `QualityMetrics` 的裁决形态）；`DependencyGraph` 25 方法按建图/检测/查询/输出四域切为四混入子模块，两自由函数 `_tarjan_scc`/`_strongconnect` 随检测域迁入同一子模块，`analyze_dependency_graph` 留门面。方法体逐字不变，仅每子模块头文件按实测全局引用补齐导入；
2. **组合类在门面，保 `__module__`**：门面 `dependency_graph.py` 定义组合类 `DependencyGraph(_DependencyGraphBuildMixin, _DependencyGraphDetectMixin, _DependencyGraphQueryMixin, _DependencyGraphExportMixin)`，类定义落点在门面使 `__module__ == "tools.scripts.dependency_graph"` 与拆分前一致（沿 ADR-104 决策 4 与 ADR-107 决策 2 先例）；门面 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401 的绕法，同 ADR-099/103 门面形态——门面现以显式别名导入形态再导出，整合时以 `ruff`/门面形态复核回填）；`misc_runner` 与两测试文件的导入语句零改动，门面与子模块再导出须为同一类对象；
3. **`TYPE_CHECKING` 声明块**：混入间 `self.` 互调（输出域调查询域、检测域调建图域的 `nodes`/`edges` 等共享属性）以 `TYPE_CHECKING` 声明块声明（运行期无属性、不遮蔽真实实现），沿 ADR-101 决策 3 与 ADR-104 决策 4 形态；组合后 MRO 可达性由定向测试覆盖（`analyze_dependency_graph` 与四域入口全路径）。基线不新增条目（沿 ADR-102 决策 2），本文件 `structure` 条目删除、arch 版同名条目不动；
4. **arch 版关系只登记不决断（未决登记）**：本 ADR 只拆 `tools/scripts/dependency_graph.py` 一个文件，不触碰 `rules_engine/arch/dependency_graph.py`。「两份同名 `DependencyGraph` 实现裁定一份真源」（或更名消歧）为 P2#3 后续项如实登记，本 ADR 不决断；登记依据为本节同名异物核查结论——两实现语义（SBOM 包图 vs 源码目录图）、消费面（misc_runner vs arch 层）互不重叠，当前无证据表明可直接合并。后续裁决须另立 ADR 并附两实现 API 对照证据；
5. **迁移脚本不入库**：一次性 AST/行段切分脚本执行后删除（沿 ADR-103 决策 5），逐字搬移等价性由方法集合核对（原 25 方法 + 4 小类 + 2 自由函数 + 1 便捷函数 = 子模块与组合类集合）与定向测试证明。

## 后果

- ✅ 581 行单文件收敛为门面 91 行 + 五子模块（60-176 行），全部 ≤300 行生效阈值；`misc_runner` 导入面与两测试文件导入语句零改动；
- ⚠️ 「子模块混入 + 门面组合类」双层结构（ADR-104 后果同型）：直接自任一混入子模块导入者将缺其他域方法，门面是唯一聚合点；门面 docstring 已登记该消费须知，新增消费须从门面导入，本条为登记项而非已消除风险；
- ⚠️ 四小类 `__module__` 已变（models 子模块，决策 1）；`DependencyGraph` 组合类 `__module__` 保全。后续若有按类全名拼路径的反射代码须经门面导入复核（当前无引用证据）；
- ⚠️ 同名异物并存未消解（决策 4）：`DependencyGraph` 类名在两包中并存，靠全限定路径区分；真源裁定为 P2#3 未决项，任何后续合并/更名须以新 ADR 为据。

## 相关决策

- ADR-107：`_case_quality` 拆分（组合类留门面保 `__module__`、models 迁类先例）
- ADR-104：`_ast_walkers` 拆分（组合形态与 `TYPE_CHECKING` 声明块先例、子模块直引缺方法登记）
- ADR-103：supply_runner 拆分（门面 `__all__` 形态、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）

## 验证

- 整合复验通过。命令：`python -m pytest tests/test_dependency_graph.py tests/test_misc_runner_round2.py tests/test_arch_layer_round.py tests/test_dependency_graph_resolution.py -q`；定向四文件 94 passed（车道工报告，主会话集成批复跑一致）。
- arch 同名异物未波及：`rules_engine/arch/dependency_graph.py` 与消费方（`arch/__init__.py`、`layer_checker.py`、arch 测试）原样未动，属既有独立实现；二者「唯一真源」裁定仍留 P2#3（本 ADR 不预断）。
- 方法集合核对：原 25 方法按域归属（build 8、detect 6 含模块级 `_tarjan_scc`/`_strongconnect`、query 6、export 5），四小类整迁 `_dependency_graph_models.py`；门面组合类 `DependencyGraph.__module__ == "tools.scripts.dependency_graph"`，四小类经门面与子模块 `is` 同一，pickle 往返自洽（旧以门面路径序列化的 pickle 为已登记风险，仓内无 pickle 引用）。
- `ruff check` + `ruff format --check` + `mypy` 六文件全绿（主会话独立复核）。
- `ai_quality_gate.check_file` 五检查六文件全过、0 issues；行数实测：门面 91、`_build` 130、`_detect` 176、`_query` 143、`_export` 110、`_models` 60（全 ≤300）。
- `baseline recompute`：本文件 structure 条目已随六拆统一删除（基线 54/43→48/37，见 ADR-115 基线节），arch 版条目原样保留，零新存量。
- 远程 CI 以推送后新 run 结果为准。
