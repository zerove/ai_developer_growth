# ADR-113: _sc_sbom 拆分（SBOMGenerator 按方法域切混入、组合类留门面保 __module__ 与类调用形态）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/_sc_sbom.py`（640 行，单类 `SBOMGenerator` 621 行、35 方法）按方法域拆为门面与混入子模块，组合类 `SBOMGenerator` 在门面定义以保 `__module__ == "tools.scripts._sc_sbom"`；`supply_chain.py` 再导出面与各测试类调用面逐字保全。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`_sc_sbom.py` 640 行，顶层仅 `logger` 与单类 `SBOMGenerator`（20-640 行，621 行，35 方法，含 `__init__`）。方法按生态域自然成组：生成入口（`generate_from_python`/`generate_from_project`/`_collect_all_dependencies`/`_dedupe_dependencies`）、Python 系解析（`_parse_python_deps`/`_parse_pyproject`/`_parse_project_dependencies`/`_parse_poetry_dependencies`/`_parse_requirements*`/`_parse_poetry_lock`/`_parse_pipenv_lock`/`_parse_poetry_dep`）、npm 系（`_parse_package_json`/`_parse_package_lock`/`_parse_npm_deps`）、Cargo 系（`_load_toml`/`_parse_cargo_toml`/`_extract_cargo_version`/`_parse_cargo_lock`/`_parse_cargo_deps`）、Go 系（`_parse_go_deps`/`_parse_go_require_line`/`_handle_require_block_marker`/`_build_go_dependency`）、其他生态（`_parse_maven_deps`/`_parse_pom_xml`/`_extract_maven_dep`/`_parse_gradle_deps`/`_parse_gemfile_deps`/`_parse_composer_deps`/`_parse_nuget_deps`）、规格解析（`_parse_dep_spec`/`_extract_specifier`）。其中 `@staticmethod` 六处：`_dedupe_dependencies`、`_parse_package_json`、`_parse_package_lock`、`_load_toml`、`_extract_cargo_version`、`_extract_specifier`。

消费面核查（落盘前实测，与主会话初步结论一致并补全）：

- `tools/scripts/supply_chain.py:36` 以 `from ._sc_sbom import SBOMGenerator as SBOMGenerator` 再导出，63 行登记于 `__all__`；`tests/test_dependency_parsers_extended.py:9-14` 自 `supply_chain` 导入 `SBOMGenerator`，以 `SBOMGenerator.__new__(SBOMGenerator)` 绕过 `__init__` 构造实例并类调用 `_parse_package_lock` 等解析方法，即无实例类调用为硬性契约；
- `tests/test_supply_chain_compliance_policy.py:316/326` 直引 `tools.scripts._sc_sbom.SBOMGenerator` 两处（实例化与 `_parse_dep_spec` 类调用）；
- `tests/test_supply_chain_unit.py:87` 类调用 `SBOMGenerator._dedupe_dependencies`，`tests/test_supply_chain_round2.py:195/211` 类调用 `_parse_package_json`/`_parse_package_lock`，另有大量实例方法调用（`_parse_pyproject`/`_parse_poetry_lock`/`_parse_cargo_toml`/`_parse_go_deps`/`_parse_maven_pom`/`_parse_gradle_deps`/`_parse_gemfile_deps`/`_parse_composer_deps`/`_parse_nuget_csproj` 等经夹具实例）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`，含末行换行口径亦超），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除（原文件 structure 存量随拆分删除，基线总量以整合时实测为准，本 ADR 不锁总量数字），新代码不进存量。

优化计划口径登记：本文件在优化计划「不做项」中明示为合格降级，含 10 处带日志的宽泛捕获（本 ADR 起草时实测 `except (OSError, ...)` 形态共 10 处，另有 `except OSError` 四处，均带 `logger.debug` 与 `# noqa: BLE001` 说明）与 `type: ignore[attr-defined]` 六处（152/167/490-493 行）。本 ADR 拆分限逐字搬移，不顺带改捕获语义；`type: ignore` 处置待侦察结论，不在本波次内预断。

## 决策

1. **单类按方法域切混入，逐字搬移**：`SBOMGenerator` 35 方法按生态域切为若干混入子模块（生成入口与去重、Python 系、npm/Cargo 系、Go 系、其他生态、规格解析的最终分界以落盘实测为准），方法体、docstring、装饰器逐字不变，仅每子模块头文件按实测全局引用补齐导入（`json`/`re`/`Path`/`tomllib`/`ET`/`SBOM`/`Dependency`/`logger` 等）；跨域互调经 `self.` 在组合类 MRO 可达，搬移不改语义，无需门面解析器（本模块无测试 patch 面）；
2. **组合类在门面，保 `__module__` 与类调用形态**：门面 `_sc_sbom.py` 定义组合类 `SBOMGenerator`（继承各域混入），类定义落点在门面使 `__module__ == "tools.scripts._sc_sbom"` 与拆分前一致（ADR-104 决策 4、ADR-107 决策 2、ADR-112 决策 2 先例）；`@staticmethod` 六处形态逐字保全，实例方法保持实例方法形态，不得为绕类调用而改签名；`SBOMGenerator.__new__(SBOMGenerator)` 绕构造用法与类调用 `_parse_package_lock`/`_parse_package_json`/`_dedupe_dependencies` 须在拆分后继续可用；门面 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态）；`supply_chain.py:36` 导入语句与 `__all__` 登记零改动，门面与再导出须为同一类对象；
3. **宽泛捕获与 `type: ignore` 不在本波次处置（未决登记）**：10 处带日志宽泛捕获与 6 处 `type: ignore[attr-defined]` 随方法逐字迁入子模块，语义与注释原样保留；`type: ignore` 是否可精确化或删除待侦察结论，整合时回填，未关闭前不得宣称该项已处置；
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 35 方法 = 子模块与组合类集合、`@staticmethod` 六处形态不变）与定向测试证明（沿 ADR-103 决策 5）。

## 后果

- ✅ 640 行单文件收敛为门面 + 域混入子模块，`supply_chain` 再导出面与多语言解析行为零改动；
- ⚠️ 类调用面为硬性契约：`__new__` 绕构造与三处类调用（`_parse_package_lock`/`_parse_package_json`/`_dedupe_dependencies`）若迁入混入后形态漂移将静默失效，须经定向测试复验（决策 2）；
- ⚠️ 宽泛捕获 10 处与 `type: ignore` 六处随迁保留，处置结论待回填（决策 3），未关闭前不得宣称已清理；
- ⚠️ 跨域 `self.` 互调依赖组合类完整 MRO，直接从子模块导入混入类者将缺其他域方法；当前消费方均经门面取类，新增消费须从门面导入。

## 相关决策

- ADR-107：_case_quality 拆分（组合类留门面保 `__module__` 先例）
- ADR-112：dependency_graph 拆分（单类按域切混入、组合类保 `__module__` 先例）
- ADR-104：_ast_walkers 拆分（按域切混入、组合类形态先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-103：supply_runner 拆分（门面 `__all__` 形态、逐字搬移与集合核对先例）

## 验证

- 整合复验通过。命令：`python -m pytest tests/test_dependency_parsers_extended.py tests/test_supply_chain_unit.py tests/test_supply_chain_round2.py tests/test_supply_chain_compliance_policy.py -q`；定向四文件 101 passed（车道工报告，主会话集成批复跑一致）。
- 类调用与绕构造：`test_dependency_parsers_extended.py` 全过；冒烟证实 `SBOMGenerator.__module__ == "tools.scripts._sc_sbom"`、经 `supply_chain` 取类与经门面取类为同一对象、`__new__` 绕构造与类调用 `_parse_package_lock` 可用。
- 方法集合核对：原 35 方法逐字对账（`@staticmethod` 六处形态不变），切分归属：门面 48、`_collect` 102、`_python` 212、`_javascript` 66、`_cargo_go` 167、`_others` 178。
- `type: ignore` 处置关闭（决策 3）：六处随方法逐字迁入（`_sc_sbom_others.py` 四处、`_sc_sbom_python.py` 两处，`[attr-defined]`），未删除、未精确化，语义与注释原样保留；10 处带日志宽泛捕获同步逐字保全（迁移后 `BLE001` 标注十处实测：python 4、javascript 2、cargo_go 3、others 1），不在本波次内另行处置。
- `ruff check` + `ruff format --check` + `mypy` 六文件及消费方 `supply_chain.py` 全绿（主会话独立复核）。
- `ai_quality_gate.check_file` 五检查六文件全过、0 issues；行数（门面及各子模块 ≤300）见上。
- `baseline recompute`：本文件 structure 条目已随六拆统一删除（基线 54/43→48/37，见 ADR-115 基线节），零新存量。
- 远程 CI 以推送后新 run 结果为准。
