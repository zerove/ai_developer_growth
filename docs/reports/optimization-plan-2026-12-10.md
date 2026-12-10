# 四路并行分析综合优化方案（2026-12-10）

> 来源：设计层（microbe，报告
> `docs/reports/design-layer-optimization-analysis-2026-12-10.md`，
> 提交 `d973904`）、架构层（clover/cactus）、实现层（hibiscus/sunflower）、
> 文档与测试层（blossom）五份只读分析，协调者去重合并并抽查复核。
> 复核结论：协调者独立实测 `ls SPEC.md`（不存在）、
> `.jcode/hooks.json:44` 的 `files_contain('design/')` 条件、
> `docs/architecture/README.md:29` 的 `[[docs/MOC]]` 断链、
> `tools/scripts/hooks/supply_runner.py` 1443 行、
> `auto_fix.py` 957 行、`_common.py` 577 行被 69 个文件导入、
> `quality_gate.py` 812 行 / `ai_quality_gate.py` 646 行，
> 与各路报告一致。
> 一处更正：hibiscus/sunflower 已证实危险 `shell=True` 模板位于
> `tools/scripts/rules_engine/auto_fix.py:53-56`（py-os-system 规则），
> 属规则字符串而非真实代码调用，但它由自动修复实际写盘，风险成立。
> 另：与 clover 的 P1#4 不同，`.jcode/scripts/_common.py` 经 hibiscus
> 核读已是 57 行转发垫片（正例），并非同名异物复制，不必改名。

## 现状基线（各路实测汇总）

- 代码：`tools/scripts/` 309 个 Python 文件、57,844 行，顶层扁平 150 个、
  下划线私有碎片 66 个；`rules_engine/checker.py` 343 行门面扇出 43。
- 测试：`tests/` 314 个测试文件、5,104 个用例（65,774 行）；`ruff check`
  与 `mypy --strict` 当前全过，主要问题位于门禁覆盖不到的运行时层。
- 文档：`docs/` 423 篇 md，339 篇有 frontmatter；`mkdocs.yml` 导航仅约 90
  条，超三百篇不在导航内；`docs/MOC.md` 计数已漂移（写 47，实测 48）。
- 已知正例（不要误伤）：`.jcode/scripts/_common.py` 转发垫片、
  `_sc_sbom.py` 带日志降级、ADR 生成索引单源化、模板字符串长函数。

## P0 立即修（小改动、恢复门禁真实性，约 1-2 人日）

| 项 | 证据 | 改法 | 工作量 |
|---|---|---|---|
| 删除危险修复模板 | `rules_engine/auto_fix.py:53-58` 的 py-os-system 规则把 `os.system(...)` 替换为 `subprocess.run(..., shell=True)`，与本仓治理规则矛盾，且 `[^)]+` 遇嵌套括号截断 | 删除该规则（`os.system` 只报告不自动修复），同步回归夹具 | S |
| 子进程超时 | `subprocess.run` 83 处、33 处无 timeout；门禁入口 `hooks_runner`/`governance-auditor` 均在内 | `_common.run_command` 默认 timeout=300；33 处按类补 60-600s | S-M |
| 配置吞错 | `_common.py:315-324 load_yaml` 任意异常返回 None，无日志 | 收窄为 `except (OSError, yaml.YAMLError)` 并记录警告，返回语义不变 | XS |
| SPEC 悬空 | 根 `SPEC.md` 不存在，`AGENTS.md` 与 `context-sync.py` 却以其为审计输入，缺文件时跳过并返回 0（fail-open） | 补真实 `SPEC.md`（从 `.adg/rules.yml` 提炼可审计条目）并让审计对象指向代码 diff；或删该宣称改直调规则引擎；缺文件必须非零退出 | M |
| hooks 设计评审触发条件 | `.jcode/hooks.json:44` 条件为不存在的 `design/`、`spec/` 目录 | 改为 `docs/specs/`、`docs/architecture/`、`docs/adr/`、`agents/`，并加路径存在性自检 | S |
| 架构索引断链 | `docs/architecture/README.md:29` 的 `[[docs/MOC]]` 无法解析 | 改为相对链接 `../MOC.md`，了结设计层唯一断链 | XS |
| scheduled 双执行器 | `.jcode/hooks_runner.py` 的 scheduled 不读 cron 字段全量执行，与 `scheduled_dispatch.py` 并行 | `hooks_runner scheduled` 委托 `scheduled_dispatch --due-now`，入口写清唯一路径 | S |

## P1 结构收敛（需要 ADR 先行，一次一条路径，约 1-2 周迭代）

1. **门禁入口单源化**：`quality_gate.py`（812 行）/ `ai_quality_gate.py`
   （646 行）/ `hooks_runner.py`（849 行）/ `rules_engine.checker` 四路并行。
   定 `hooks_runner` 为唯一编排入口，其余降为被调用检查器；行数阈值只保留
   `rules_engine.max_lines_per_file` 一处（ADR-088 已声明双来源）。
2. **规则加载唯一实现**：`load_rules` 类入口 4 处、`_merge_rules` 语义分叉
   （`loader.py:34` 注释自承曾分叉出行为差异）。以 `rules_engine/rule_loader.py`
   为唯一实现，其余改薄封装。语言探测 5-7 处实现同步收敛至单一函数。
3. **增量文件逻辑收口**：三处 git diff 实现（超时 10/30s、过滤参数 ACM/ACMR、
   回退策略均不一致）合并为 `_common.git_changed_files` 一个权威实现。
4. **路径锚定单源**：`get_project_root` 四份（`_common`/`app_config`/
   `_jcode_cli_discovery`/`_paths`），收敛到 `_paths.py`，旧名保留转发。
5. **`.jcode/scripts` 游离层纳入包内**：2872 行生产逻辑在包外、动态加载、
   不可静态导入、门禁口径不一；迁入 `tools/scripts/agents/` 并纳入
   ruff/mypy/覆盖率，`.jcode/scripts` 只留转发壳。示例/生产倒置
   （multi-agent-orch 等）同批处理：示例改为反向引用生产包，
   mock 模式显式标注「演示模式」。
6. **配置模型双源**：`app_config.get_setting` 与 `config/models` dataclass
   两套词汇并行；以前者为唯一运行时源，后者改为类型化视图或随
   `quality_gate.py` 退役，补「配置项 → 唯一来源」地图。
7. **`_common.py` 拆分**：577 行混放六类职责、被 69 个文件导入。
   按职责拆 `paths/lang_detect/cache_store/ast_utils/rule_merge/output`
   子包，原名保留门面转发，导入零改动。
8. **宽泛异常收窄（分文件批）**：AST 实测 `except Exception` 155 处、
   静默 pass/continue 约 30 处。门禁路径补警告日志、解析边界收窄异常类型；
   随之以 `ruff --extend-select BLE,S,SIM` 试跑后分批入禁（先评估存量，
   吸取 UP042 先例，不要一次拉满）。
9. **错误处理规范 Python 化**：`prompt-standards.md` 错误处理节是 Rust
   `Result` 模板，与 Python 现实脱节；改为引用 ADR-074/076 的真实裁决，
   Rust 条款移入语言附录。

## P2 结构治理（降认知负荷，非紧急）

1. 扁平命名空间归域：顶层 150 文件按 `case_study/supply_chain/audit/report/
   rules/lang` 归包，66 个下划线碎片转为包内私有模块；新增拆分走真子包，
   门面文件标弃用版本（防 ADR-055 单行转发后遗症）。
2. 巨型文件续拆：`hooks/supply_runner.py`（1443 行，拆 sbom/license/secrets
   三件）、`auto_fix.py`（957 行）、`exception_manager.py`（818 行），按
   ADR-089 模式执行（拆子模块 + 门面保留语义 + 删基线条目），每个文件单独提交。
3. `checker.py` 门面瘦身（扇出 43、`X as X` 再导出收敛）、
   `language_registry.py` 纯数据移入只读数据包；`_check_files_parallel`
   双实现合并；`dependency_graph` 两份实现裁定一份真源。
4. `ai-dev-framework` 定位裁定（需产品决策）：降格为分发子包（仅 `adg-dev`
   入口与模板资源，真实现调用根包）或移入 `examples/`。技术建议前者；
   同时与其语言规则数据层（27 种语言）与 `rules_engine` 的关系一并裁定。
5. CI 工作流：40 文件 4474 行，顶层工作流改为薄触发器、逻辑全收进 `jobs-*`。
6. 示例间重复：`examples/ai-context-sync` 与 `ai-navigation` 的 providers
   五组文件哈希全等，抽 `_shared` 共享包。

## P3 文档与测试体系

1. **导航孤儿**：423 篇中 332 篇不在 mkdocs nav，`--strict` 不拦截。
   短期把 `docs/testing` 7 篇与 efficiency 主干纳入 nav；中期导航自动生成
   或加可达性门禁（MOC 头部自述当前只验解析不验可达）。
2. **双轨索引单源化**：MOC（wikilink）与 mkdocs nav（路径式）并行维护；
   `link_auditor --update-moc` 在 CI 中 `|| true` 软失败，改硬失败。
3. **frontmatter 分级门禁**：校验器只验 15 篇治理文档，83 篇无
   frontmatter。扩为分级：治理层强验、知识层只验链接。
4. **计数去手工化**：MOC 案例数等改为生成或删数字；`AGENTS.md` 目录树
   删文件级枚举；`context-management.md` 的 CONTEXT 模板对齐 ADR-061
   真实结构；两层 `AGENTS.md` 一方改纯指针。
5. **测试标记分层**：slow 仅 9 处、integration 46 处，5104 用例几乎无分层；
   补标记并提供 `-m "not slow"` 快速通道，与 hooks 的 incremental 对齐。
6. **覆盖口径盲区**：coverage source 只含 `tools+.jcode/scripts`，
   `ai-dev-framework/src` 被排除且仅 4 个测试文件；为其单列渐进 cov_min。
   另：本地未装 pytest-timeout 时 `Unknown config option: timeout` 静默失守，
   在 conftest 启动时断言插件存在。
7. **门禁阈值文档单源化**：四道门禁在四处文档复述，覆盖率数字与
   `pyproject.toml [tool.adg]`（含 `branch_cov_min=75`）脱节；
   文档改为只写指针 + 引用数值来源。
8. 规范小项：ADR-005~009 缺位在索引生成器中标注；`docs/architecture/`
   README 加设计工具矩阵；校验器增加 `agents/*.md` 模板符合度检查
   （工具数 ≤10、三段式齐全）；`architecture-v2.0.md`（568 行）拆总览分册，
   `infinite-language-support.md` 的 2 处 TODO 落 ADR 后清零；
   `ROADMAP.md`（1362 行）按周期归档，只留当前期。

## 不做项（分析员明确正例与误伤警告）

- `.jcode/scripts/_common.py` 已是转发垫片，不要再往里加逻辑。
- `_sc_sbom.py` 10 处宽泛捕获均带警告日志，属合格降级，只清其
  `type: ignore`（490-493 行改显式判空）。
- 模板数据型长函数（`get_default_template`、`generate_config`、
  `build_parser`）不拆；未见性能热点实证前不立项性能优化
  （`sleep` 4 处均为退避/实验设计；`rglob` 48 处先分段计时再说）。

## 执行编排

- 每批独立提交、独立门禁（`hooks_runner doctor + typecheck + 相关测试`），
  遵循 ADR-088 棘轮：大文件拆分一个文件一提交、同步删基线条目。
- 顺序：P0 全批（约 1-2 人日）→ P1 按 5（游离层迁移，L）先行垫底，
  再 1/2/3/4 收敛 → P2 每项单独 ADR/裁定 → P3 与各批顺带。
- 需求用户有机会时先裁定两件事：`SPEC.md` 补/删口径、ai-dev-framework 定位。
