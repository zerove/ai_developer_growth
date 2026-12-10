# 设计层优化点分析

> 范围: 本报告所称设计层指 Agent 定义、架构文档与规范、ADR、治理标准
> 与门禁口径，不含业务代码实现细节。日期: 2026-12-10
> 方法: 文件盘点 + 引用存在性检查 + 现有校验器实跑
> （`governance-docs-validator.py validate`、`link_auditor.py`）

## 现状盘点（证据）

| 资产 | 规模 | 备注 |
|---|---|---|
| `docs/agent-dev/` 规范 | 9 篇，共 1637 行 | 模板 228 行、上下文管理 345 行等 |
| `agents/*.md` | 7 篇，32~44 行/篇 | 全部遵循模板三段式（指令/工具/约束） |
| `docs/architecture/` | 8 篇 | `architecture-v2.0.md` 568 行为最大单篇 |
| `docs/specs/` | 13 篇 | 语言规范 |
| `docs/adr/` | 91 文件，ADR-001~089（86 篇） | 编号 005~009 缺位 |
| `GOVERNANCE.md` / `CONTEXT.md` / `docs/MOC.md` | 355 / 380 / 419 行 | 治理三件套 |
| 两层 `AGENTS.md` | 根 240 行、`.jcode/` 88 行 | 最后更新分别为 2026-08-22、2026-07-26 |

校验器实跑结果: `governance-docs-validator validate` 通过 15 个治理文档；
`link_auditor.py` 在 `docs/architecture` 报 1 处断链
（`docs/architecture/README.md` 的 `[[docs/MOC]]` wikilink 无法解析），
`docs/agent-dev` 无断链。根 `AGENTS.md` 与 `.jcode/AGENTS.md` 引用的
36 个路径经存在性检查全部命中（Good）。

## 优化点（按优先级）

### P0 会导致设计流程实际失效

1. **根 `SPEC.md` 不存在，但被当作审计输入**
   - 证据: `AGENTS.md:99,103` 要求 `context-sync.py audit --spec-file SPEC.md`；
     仓库根无 `SPEC.md`（仅 `docs/specs/` 语言规范 13 篇）。
   - 影响: 按文档执行必然失败或跳过合规审计，设计层最高层规范缺位。
   - 建议: 二选一并落盘：新建根 `SPEC.md`（项目级规范总纲，链接
     `docs/specs/` 与 `GOVERNANCE.md`），或把审计口径改为
     `--spec-file docs/specs/metadata-spec.md` 并同步两层 `AGENTS.md`。

2. **多 Agent 设计评审的触发条件永不命中**
   - 证据: `.jcode/hooks.json` 的 on_pr 条件为
     `files_contain('design/') || files_contain('spec/')`，
     但仓库无 `design/`、`spec/` 目录，实际目录是 `docs/specs/`。
   - 影响: 设计类变更的编排评审 hook 形同虚设，与「设计层有门禁」
     的宣称不符。
   - 建议: 条件改为 `docs/specs/`、`docs/architecture/`、`docs/adr/`、
     `agents/`，并加一条自检：hooks.json 中每个 `files_contain`
     路径必须存在。

3. **架构索引 1 处断链**
   - 证据: `link_auditor.py --internal-only docs/architecture` 报
     `docs/architecture/README.md: [[docs/MOC]]`。
   - 影响: 设计层入口文档跳转失败；其余设计文档无断链，此为孤例。
   - 建议: 改为标准 Markdown 相对链接 `../MOC.md`，并把该检查纳入
     `on_pr` 门禁（目前仅手动运行）。

### P1 规范重复与漂移风险

4. **四道门禁 / Agent 定义格式在多处重复定义**
   - 证据: `GOVERNANCE.md` 第 1~3 节、`docs/agent-dev/quality-gates.md`
     （249 行）、`quality-checklist.md`（227 行）、
     `prompt-standards.md`（253 行）四处各自定义 Gate 1~4 与模板字段。
   - 影响: 任一处改阈值/措辞，其他三处漂移；当前已现漂移——
     覆盖率 `> 80%` 在 `quality-gates.md:52,143,216`、
     `GOVERNANCE.md:134` 重复表述，而唯一机器来源是
     `pyproject.toml [tool.adg] cov_min = 80`（含 `branch_cov_min = 75`
     分支口径，文档侧完全未提）。
   - 建议: 定单一事实来源——`GOVERNANCE.md` 只保留原则与指针，
     检查清单改为查表式引用门禁编号，阈值一律写「见
     `pyproject.toml [tool.adg]`」并补分支覆盖口径。

5. **两层 `AGENTS.md` 摘要重复且更新时间不一致**
   - 证据: 根 `AGENTS.md`（2026-08-22）与 `.jcode/AGENTS.md`
     （2026-07-26）各自维护 Agent 索引与脚本表，近月漂移仅靠人工。
   - 建议: `.jcode/AGENTS.md` 明确声明为纯指针（工作流配置现已
     合并于此，但与根索引描述重叠）；根索引只留链接。或用
     `context-sync validate` 增加两文件互洽检查。

6. **架构主文档过重且无版本指针**
   - 证据: `docs/architecture/architecture-v2.0.md` 568 行单篇，
     同目录另有 `arch-rules-engine.md`、`rule-loading.md`(2026-10-29
     更新）等增量文档；`infinite-language-support.md` 含 2 处
     TODO/FIXME，为设计层唯一残留标记处。
   - 建议: v2.0 拆为「总览 + 组件分册」，每册标注状态/更新日期；
     TODO 落为 ADR 或 issue 后清零。

### P2 结构与可维护性

7. **ADR 编号缺位未说明**
   - 证据: 86 篇覆盖 ADR-001~089，005~009 共 5 个编号缺位；
     根 `ADR.md` 已正确改为生成索引指针（好实践），但缺位无说明。
   - 建议: 在 `docs/adr/ADR.md` 索引生成器输出中标注废弃/跳号，
     或补 5 篇标记 deprecated 的占位 ADR，避免读者误判遗漏。

8. **设计工具有文档无入口整合**
   - 证据: `architecture_drift_guard.py`、`arch_visualizer.py`、
     `complexity_analyzer.py`、`ai_context_manager.py` 均存在于
     `tools/scripts/`（共 150 个 py 文件），但 `docs/architecture/`
     无一篇说明何时用哪个设计工具。
   - 建议: 在 `docs/architecture/README.md` 加一节「设计工具矩阵」
     （工具/输入/输出/触发时机），与 `check-engine-contract-matrix.md`
     的契约矩阵风格对齐。

9. **Agent 定义工具清单超上限且无校验**
   - 证据: `agents/governance-auditor.md` 声明 10 个工具，
     恰在 AGENTS.md「不超过 10 个」上限上；7 篇定义均未被
     `agent-prompt-template.md` 的字段指南自动校验，
     `governance-docs-validator` 只校验治理层 15 个文档，
     不校验 `agents/` 本身。
   - 建议: 校验器增加 `agents/*.md` 模板符合度检查
     （三段式齐全、工具数 ≤ 10、指令含可验证命令）。

## 做得好、应保留的实践

- 根 `ADR.md` 改为生成索引单一数据源 + pre-commit 校验，
  已根治手工表漂移（曾缺 17 条）——可推广到其他手工索引。
- 7 篇 Agent 定义全部符合模板三段式，36 个引用路径零失效。
- 覆盖率阈值单源化到 `pyproject.toml [tool.adg]` 的方向正确，
  缺的只是文档侧引用而非复述。
- `agent-dev` 9 篇规范零断链，`check-engine-contract-matrix.md`
  等契约文档已具备矩阵化雏形。

## 建议处置顺序

1. 先修 P0 三项（补 `SPEC.md` 或改审计口径、修 hook 条件、修断链），
   均为小改动且恢复门禁真实性。
2. 再做 P1 单源化（门禁阈值与两层 AGENTS.md 指针化），可与
   `governance-docs-validator` 的校验扩展一起提交。
3. P2 按 ADR 索引生成器、架构 README 工具矩阵、校验器增项
   逐步落地。
