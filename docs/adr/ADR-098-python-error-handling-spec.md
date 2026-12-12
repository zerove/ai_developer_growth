# ADR-098: Python 错误处理规范（宽捕获收窄、失败留痕与降级可见）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `docs/agent-dev/prompt-standards.md` 错误处理节、全仓 Python 异常处理惯例的人读规范面

## 背景

优化方案 P1 第 9 项记录「错误处理规范 Python 化：`prompt-standards.md` 错误处理节是 Rust `Result` 模板，与 Python 现实脱节；改为引用 ADR-074/076 的真实裁决，Rust 条款移入语言附录」。

2026-12-12 实测复核（`git grep` 与 AST 双口径）：

1. **现行规范节 L145-169 全为 Rust 模板**：`{ErrorType}` 占位、`Result<(), CoreError>`、`map_err`/`?` 代码块（L158-169），另有 L78-79、L202-204 两处 `CoreError`/`thiserror`/`unwrap()` 条款散布在指令编写规范与示例 Agent 定义中，与仓库 Python 现实（`handle_error` 统一出口、BLE001 收窄纪律）无对应关系；
2. **Python 侧惯例现状**（全仓 `.py`，2026-12-12 实测）：
   - `except Exception` 字面行 204 行（`tools/scripts` + `.jcode/scripts` 112 行；`tests/` 47 行），AST 真捕获 `Exception` 140 处（全量捕获块 657：具体类型 322、窄化元组 193、`Exception` 140、元组含 `Exception` 2）——三数口径不同（grep 字面 / AST 捕获 / ruff 门禁面），引用时须注明口径，详见后果第 3 条；
   - `BLE001` noqa 共 174 处（`tools/scripts` + `.jcode/scripts` 144 处），**全部带理由**（`-- 理由` 134 处、单 `- 理由` 39 处、`— 理由` 1 处），无理由纯 noqa 为 0，满足 ADR-097「无理由纯 noqa 视为未处置」的验收基线；
   - `handle_error` 引用 42 处（定义于 `tools/scripts/_common_errors.py:12`，42 处覆盖 `tools/scripts` 与 `.jcode/scripts` 转发壳），是 CLI 顶层统一出口的现行实现；
   - 降级可见性靠**结构计数**而非日志行承担：`degraded` 字面 101 行、`降级` 99 行，`logger.warning` 同行含降级字样仅 1 处（`checker.py:314`），主体是 `failed_files`/`cache_degraded` 计数与 `semantic-degraded` 标记；
   - 链式重抛 `raise ... from` 仅 7 处，现行惯例以「收窄或留痕」为主，链式重抛属推荐而非现状；
   - AST 静默块（块体仅 `pass`/`continue`）88 处（`pass` 48 + `continue` 40），但 ruff 门禁面（`tools/scripts` + `.jcode/scripts`）经本 ADR 落盘前修正后为 0（见后果第 4 条）；
3. **真实裁决链已存在**：ADR-064（语义检查降级必须可见、禁止 fail-open）、ADR-074（worker 失败不得静默丢结果、`failed_files` 计数留痕）、ADR-076（返回 `None` 与抛异常同等不可见、并行/串行路径对齐）、ADR-097（BLE001/SIM 分批入禁、解析边界收窄、真边界带理由 noqa）。规范节须引用此链而非另立模板。

## 决策

1. **规范正文 Python 化**：`prompt-standards.md`「错误处理规范」节改写为 Python 异常分层条款，依据链为 ADR-064/074/076/097：
   - 解析边界（YAML/JSON/TOML/AST 加载）收窄为具体异常类型元组，如 `(OSError, UnicodeDecodeError, ValueError, TypeError, AttributeError)`，且必须包含解析库的真实异常基类（`yaml.YAMLError` 而非仅假定 `ValueError`——`cd93767`/`7fcbbb7` 两次实证：`ParserError`、`ComposerError` 均属 `YAMLError` 非 `ValueError`）；
   - 真外部边界（网络、子进程、插件动态加载、CLI 顶层分发）保留宽捕获者，须同时满足三要件：`# noqa: BLE001 -- 理由` 标注真边界、失败留痕（`failed_files` 式计数或 `logger.warning`）、注明继续/降级语义；
   - CLI 顶层统一经 `handle_error`（`tools/scripts/_common_errors.py`）转 stderr + 退出码，不在各入口自创错误输出格式；
   - 失败不得静默丢结果：逐项失败须计数或记录后继续（ADR-074/076），返回 `None`/空结果与抛异常同等留痕，并行与串行路径行为对齐；
   - 降级路径必须可见（ADR-064）：禁止 fail-open 的降级，降级须以结构计数或标记暴露，不以「无日志」代替「无失败」；
   - 静默块红线：`try/except/pass`、`try/except/continue` 须补日志、显式重抛，或改带理由标注（`S110`/`S112` 处置面），禁止新增无理由静默块；
   - 链式重抛 `raise X(...) from e` 列为推荐实践（现仅 7 处，不回溯改造存量）；
2. **Rust 条款移入语言附录**：`Result`/`map_err`/`?` 模板代码块与 `CoreError`/`thiserror`/`unwrap()` 条款整段移入新增「语言附录：Rust 错误处理」；语言无关原则（错误信息必须包含上下文：文件名、操作、原因；禁止裸崩溃）保留在正文以 Python 表述复述。示例 Agent 定义（L195 起 `core-engineer`）属附录示例，不动其 crate/`cargo bench` 语境；
3. **noqa 理由格式定式**：`# noqa: BLE001 -- 理由` 为标准式；单 `- 理由`（39 处存量）列为兼容存量、不再新增；无理由纯 noqa 视为未处置（ADR-097 后果条款复述为审查红线），现状 0 处为验收基线；
4. **不新增门禁规则**：本 ADR 只把 ADR-097 的门禁纪律写成人读条款，不动 `pyproject.toml`。`S110`/`S112` 维持「不单独入 select、与 `BLE001`/`SIM105` 同面处置」的既有决定（pyproject 注释在案）；
5. **一次一条路径**：本项只改 `prompt-standards.md` 错误处理节与附录，引用数字注明口径（grep 字面 204 / AST 捕获 140 / ruff 门禁面以 `ruff check` 实测为准），不引用 ADR-097 的 157/105 旧数而不注口径。

## 后果

- ✅ 错误处理规范与仓库 Python 现实（`handle_error`、BLE001 收窄、结构计数留痕）对齐，新 Agent 定义不再照抄 Rust 模板；
- ✅ 依据链收敛为 ADR-064/074/076/097 四份真实裁决，规范节可追溯、可证伪；
- ⚠️ 三口径数字（grep 204 / AST 140 / 门禁面）易混用：引用 `except Exception` 总数时必须注明口径，门禁面以 `ruff check --select BLE001,S,SIM` 实测为准；
- ⚠️ 落盘前实测修正一条既有标注错误：`ba9349f` 在 4 处 except 体内行加的 `# noqa: S110/S112` 注释锚点错误（诊断锚在 `except` 行，体内注释不抑制诊断），本 ADR 落盘时已将四处 noqa 合并至 `except` 行（`# noqa: BLE001, S112 -- …`），`ruff check --select S110,S112 tools/ .jcode/scripts/` 现为 0。此前记录的「门禁面剩 3 处」实为 4 处（`tools/ai_recommender/__init__.py:127`、`tools/scripts/_lang_registry.py:151`、`tools/scripts/adg_cli/_paths.py:67`、`tools/scripts/rules_engine/semantic_rules.py:247`），均为锚点误置而非未处置；
- ⚠️ 单 `- 理由` 格式存量 39 处与新标准式 `-- 理由` 并存，后续触碰时顺带对齐，不单独立项清理。

## 相关决策

- ADR-064：语义检查降级必须可见，禁止 fail-open（降级可见的裁决源头）
- ADR-074：worker 失败不得静默丢结果，必须留下可追溯痕迹（`failed_files` 计数）
- ADR-076：worker 返回 None 与抛异常同等不可见，并行路径必须一并留痕（失败形态穷举）
- ADR-097：宽捕获收窄与 `BLE001`/`SIM`/`S110`/`S112` 分批入禁（门禁依据与 noqa 纪律源头）
- `cd93767`、`7fcbbb7`：`yaml.YAMLError` 非 `ValueError` 子类的两次实证（收窄元组必须含真实基类）
